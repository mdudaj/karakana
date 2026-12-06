"""Bounded detached supervision with fixed fake worker transport."""

from __future__ import annotations

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import math
import signal
import stat
import subprocess
import sys
from time import sleep, time

from .manifest import campaign_mode
from .preflight import git_identity, preflight
from .store import MAX_WORKERS, CampaignStore, Claim

MODULE = "karakana.campaigns.supervisor"


def start_service(store: CampaignStore, campaign_id: str) -> None:
    """Ask the user service manager to detach the bounded coordinator."""
    prefix = _unit_prefix(store, campaign_id)
    unit = f"{prefix}-{os.urandom(6).hex()}.service"
    remaining = max(1, math.ceil(store.control(campaign_id)["deadline"] - time()))
    command = [
        "systemd-run", "--user", "--quiet", "--collect", f"--unit={unit}",
        "--expand-environment=no", "--property=Type=exec", "--property=KillMode=control-group",
        "--property=UMask=0077", f"--property=RuntimeMaxSec={remaining + 30}s", f"--working-directory={store.root}",
        f"--setenv=PYTHONPATH={_module_root()}", f"--setenv=PATH={os.environ.get('PATH', os.defpath)}",
        sys.executable, "-m", MODULE, "supervise", campaign_id,
    ]
    try:
        subprocess.run(command, check=True, timeout=15, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
        store.launch_failed(campaign_id)
        raise ValueError("The transient supervisor could not start. Check the user service manager.") from error


def stop_service(store: CampaignStore, campaign_id: str) -> None:
    """Cancel this campaign and stop its transient services, then reconcile."""
    store.set_control(campaign_id, "cancelled")
    prefix = _unit_prefix(store, campaign_id)
    try:
        service_names = subprocess.run(
            ["systemctl", "--user", "list-units", "--all", "--type=service", "--no-legend", "--plain",
             f"{prefix}-*.service"],
            check=True, timeout=10, capture_output=True, text=True,
        ).stdout
        units = [line.split()[0] for line in service_names.splitlines() if line.startswith(f"{prefix}-")]
        if units:
            subprocess.run(["systemctl", "--user", "stop", *units],
                           check=True, timeout=20, capture_output=True)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Cancellation was saved. The user service manager could not confirm the stop.") from error
    finally:
        with _lock(_run_dir(store, campaign_id) / "supervisor.lock") as lock:
            if lock is not None:
                reconcile(store, campaign_id)


def supervise(store: CampaignStore, campaign_id: str) -> None:
    directory = _run_dir(store, campaign_id)
    # Concurrent wake-ups wait for the preceding supervisor or observe terminal state.
    while store.control(campaign_id)["state"] == "active":
        with _lock(directory / "supervisor.lock") as lock:
            if lock is not None:
                _dispatch(store, campaign_id)
                return
        if time() >= store.control(campaign_id)["deadline"]:
            store.set_control(campaign_id, "budget_exhausted")
        sleep(0.1)


def _dispatch(store: CampaignStore, campaign_id: str) -> None:
    workers = {}
    if store.control(campaign_id)["deadline"] <= time():
        store.set_control(campaign_id, "budget_exhausted")
    if store.control(campaign_id)["state"] == "active":
        store.recheck_group(campaign_id)
    while True:
        control = store.control(campaign_id)
        if control["state"] == "active" and control["deadline"] <= time():
            store.set_control(campaign_id, "budget_exhausted")
            control = store.control(campaign_id)
        if control["state"] in {"cancelled", "budget_exhausted"}:
            _interrupt(workers)
        workers = {attempt: process for attempt, process in workers.items() if process.poll() is None}
        reconcile(store, campaign_id)
        if control["state"] == "active":
            while len(workers) < MAX_WORKERS and (claim := store.claim(campaign_id, supervised=True)) is not None:
                try:
                    workers[claim.attempt] = _launch(store, claim)
                except OSError:
                    # The attempt has no receipt. Reconciliation checks its lock before retrying.
                    reconcile(store, campaign_id)
            tasks = store.status(campaign_id)["tasks"]
            if all(task["state"] not in {"pending", "running"} for task in tasks):
                store.set_control(campaign_id, "drained")
                return
        elif not store.attempts(campaign_id):
            return
        sleep(0.1)


def reconcile(store: CampaignStore, campaign_id: str) -> None:
    """Settle only attempts with no living lock holder."""
    manifest = store.manifest(campaign_id)
    mode = campaign_mode(manifest)
    for claim in store.attempts(campaign_id):
        directory = _attempt_dir(store, claim)
        with _lock(directory / "worker.lock") as lock:
            if lock is None:
                continue
            receipt_path = directory / "receipt.json"
            if not receipt_path.exists():
                store.recover_interrupted(claim)
                continue
            try:
                receipt = _read_receipt(receipt_path, claim, mode, legacy=manifest["version"] == 1)
            except (OSError, ValueError):
                store.finish(claim, issue="The worker receipt could not be verified. Inspect the attempt evidence.",
                             receipt=str(receipt_path))
            else:
                store.finish(claim, checks=receipt["checks"], issue=receipt["issue"], receipt=str(receipt_path))


def _launch(store: CampaignStore, claim: Claim) -> subprocess.Popen:
    directory = _attempt_dir(store, claim)
    with _lock(directory / "worker.lock") as lock:
        if lock is None:
            raise ValueError("A worker already owns this attempt.")
        with (directory / "worker.log").open("a", encoding="utf-8") as log:
            env = {key: value for key, value in os.environ.items() if key in {"PATH", "LANG", "LC_ALL"}}
            env["PYTHONPATH"] = str(_module_root())
            return subprocess.Popen(
                [sys.executable, "-m", MODULE, "worker", claim.campaign_id, claim.attempt, str(lock)],
                cwd=store.root, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                pass_fds=(lock,), start_new_session=True,
            )


def _worker(store: CampaignStore, campaign_id: str, attempt: str, lock: int) -> None:
    claim = next((entry for entry in store.attempts(campaign_id) if entry.attempt == attempt), None)
    if claim is None:
        raise ValueError("No current claim for this worker.")
    directory = _attempt_dir(store, claim)
    with os.fdopen(lock, "rb"):
        if not os.path.samestat(os.fstat(lock), (directory / "worker.lock").stat()):
            raise ValueError("The inherited worker lock does not match the claim.")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        control = store.control(campaign_id)
        if control["state"] in {"cancelled", "budget_exhausted"} or time() >= control["deadline"]:
            return
        manifest = store.manifest(campaign_id)
        result = preflight(store.root, manifest, [claim.task])[0]
        issue = None
        checks = None
        if result["issues"]:
            issue = "Readiness changed before dispatch. " + " ".join(result["issues"])
        else:
            try:
                _prepare_workspace(claim, directory, lock)
            except (OSError, ValueError, subprocess.SubprocessError):
                issue = "The pinned worktree could not be prepared. Inspect the attempt evidence."
            else:
                if claim.task["id"] in control["blocked"]:
                    issue = "The simulation encountered an unexpected prerequisite."
                else:
                    checks = dict.fromkeys(claim.task["checklist"], True)
        _write_receipt(directory, claim, mode=campaign_mode(manifest), issue=issue, checks=checks)


def _prepare_workspace(claim: Claim, directory: Path, lock: int) -> None:
    repository = Path(claim.task["repository"])
    checkout = directory / "checkout"
    subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
         "worktree", "add", "--quiet", "--detach", "--no-checkout", str(checkout), claim.task["base"]],
        cwd=repository, check=True, timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        pass_fds=(lock,),
        env={**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"},
    )
    if git_identity(checkout) != (claim.task["base"], claim.task["common_dir"]):
        raise ValueError("The prepared worktree does not match the approved checkout.")


def _write_receipt(
    directory: Path, claim: Claim, *, mode: str, issue: str | None, checks: dict | None,
) -> None:
    body = {"campaign": claim.campaign_id, "attempt": claim.attempt, "task": claim.task["id"],
            "mode": mode, "issue": issue, "checks": checks}
    temp = directory / "receipt.tmp"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(body, stream)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, directory / "receipt.json")
    directory_fd = os.open(directory, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def _read_receipt(path: Path, claim: Claim, mode: str, *, legacy: bool) -> dict:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Worker receipt must be a regular file.")
        body = stream.read(65537)
    if len(body) > 65536:
        raise ValueError("Oversized worker receipt.")
    receipt = json.loads(body)
    if legacy and isinstance(receipt, dict) and "mode" not in receipt:
        receipt["mode"] = "implementation"
    if (not isinstance(receipt, dict) or set(receipt) != {"campaign", "attempt", "task", "mode", "issue", "checks"}
            or receipt["campaign"] != claim.campaign_id or receipt["attempt"] != claim.attempt
            or receipt["task"] != claim.task["id"] or receipt["mode"] != mode):
        raise ValueError("The receipt does not identify this attempt.")
    issue, checks = receipt["issue"], receipt["checks"]
    if not ((isinstance(issue, str) and issue and checks is None)
            or (issue is None and isinstance(checks, dict))):
        raise ValueError("The worker did not report a valid result.")
    return receipt


def _interrupt(workers: dict) -> None:
    for process in workers.values():
        if process.poll() is None:
            try:
                # The child is ours and cannot be reaped/reused before this poll returns.
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                continue


@contextmanager
def _lock(path: Path):
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield None
        else:
            yield fd
    finally:
        # The subprocess may hold a duplicate of this open file description.
        os.close(fd)


def _run_dir(store: CampaignStore, campaign_id: str) -> Path:
    store.control(campaign_id)
    return _private_dir(store.path.parent / "runs" / campaign_id)


def _attempt_dir(store: CampaignStore, claim: Claim) -> Path:
    return _private_dir(_run_dir(store, claim.campaign_id) / claim.attempt)


def _private_dir(path: Path) -> Path:
    if path.resolve() != path:
        raise ValueError("Campaign evidence storage must not use symbolic links.")
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    return path


def _unit_prefix(store: CampaignStore, campaign_id: str) -> str:
    store.control(campaign_id)
    root_key = hashlib.sha256(os.fsencode(store.root)).hexdigest()[:12]
    return f"karakana-campaign-{root_key}-{campaign_id}"


def _module_root() -> Path:
    return Path(__file__).resolve().parents[2]


def main() -> None:
    role, campaign_id, *arguments = sys.argv[1:]
    store = CampaignStore(Path.cwd())
    if role == "supervise" and not arguments:
        supervise(store, campaign_id)
    elif role == "worker" and len(arguments) == 2:
        _worker(store, campaign_id, arguments[0], int(arguments[1]))
    else:
        raise SystemExit("Invalid supervised worker arguments.")


if __name__ == "__main__":
    main()
