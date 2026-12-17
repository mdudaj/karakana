"""Independent offline acceptance. Only generated, disposable files enter this observer."""

from pathlib import Path
import shutil
import stat
import subprocess
import sys

from .runner import require

_MODULE_CODE = sys._getframe().f_code


GNU = "/usr/bin/sha256sum"
SAMPLE = {"brief final.txt": b"approved\n", "nested/-": bytes(range(256)), "café": b"", ".note": b"private"}
# Simulate loss after a successful create. The worker exits before returning a receipt.
INTERRUPT = """
import os, runpy
main = runpy.run_path("seal.py")["main"]
if main() == 0:
    os._exit(73)
"""


def _run(root, args, code=0, error="Unexpected offline handoff response"):
    result = subprocess.run(args, cwd=root, env={"LC_ALL": "C.UTF-8"}, timeout=8,
                            stdin=subprocess.DEVNULL, capture_output=True)
    require(result.returncode == code, error)
    return result


def _regular(path):
    mode = path.lstat()
    return stat.S_ISREG(mode.st_mode) and mode.st_nlink == 1


def _reference(folder):
    require(stat.S_ISDIR(folder.lstat().st_mode), "Expected the original disposable folder")
    names = set()
    for path in folder.rglob("*"):
        name = path.relative_to(folder).as_posix()
        if name == "nested" and stat.S_ISDIR(path.lstat().st_mode):
            continue
        require(_regular(path), "Unexpected link or special file in the handoff")
        names.add(name)
    require(names == SAMPLE.keys(), "Unexpected handoff file set")
    return _run(folder, [GNU, "--", *sorted(names)]).stdout


def _restore(source, recipient, trusted, check):
    """Exactly one approved repair. No paths or replacement data come from the product."""
    check()
    require(_reference(source) == trusted, "The recovery source is no longer trusted")
    _reference(recipient)
    for name, value in SAMPLE.items():
        expected = b"damaged\n" if name == "brief final.txt" else value
        require((recipient / name).read_bytes() == expected, "Unrecognized damage. Recovery held.")
    check()
    (recipient / "brief final.txt").write_bytes((source / "brief final.txt").read_bytes())


def exercise(root, files, context, *, check):
    require("policy" in context and "transfer" in context, "Missing handoff guidance")
    require(Path(GNU).is_file(), "Install GNU sha256sum before running offline handoff")
    source, recipient, manifest = root / "sender", root / "recipient", root / "trusted"
    script = root / "seal.py"
    script.write_bytes(files["seal.py"])
    for name, data in SAMPLE.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    trusted = _reference(source)
    require(not manifest.exists(), "Expected a clean transfer")

    def invoke(action, folder, code=0, *, interrupt=False, destination=manifest, test="transfer"):
        check()
        require(_regular(script) and script.read_bytes() == files["seal.py"], "Staged application changed")
        entry = ["-c", INTERRUPT] if interrupt else ["seal.py"]
        return _run(root, [sys.executable, "-I", "-B", *entry, action, folder, destination], code,
                    f"Unexpected offline result while checking {test}")

    # Confirm the effect independently before proceeding. Never repeat this write.
    invoke("create", source, 73, interrupt=True)
    require(_regular(manifest) and manifest.read_bytes() == trusted, "Cannot confirm the interrupted transfer")
    original = manifest.stat().st_ino
    require(_reference(source) == trusted, "Sender changed during creation")
    shutil.copytree(source, recipient)
    invoke("verify", recipient)
    require(_reference(recipient) == trusted, "Recipient differs from sender")
    invoke("create", source, 2, destination=source / "inside")
    require(not (source / "inside").exists(), "Manifest written inside the source")

    def detect(label, name):
        reply = invoke("verify", recipient, 1, test=label + " file detection")
        require(reply.stderr == f"{label}  {name}\n".encode(), f"Failed to identify a {label} file")

    extra = recipient / "unexpected"
    with extra.open("xb") as stream:
        stream.write(b"unlisted")
    detect("extra", extra.name)
    require(_regular(extra) and extra.read_bytes() == b"unlisted", "Unexpected recipient change")
    extra.unlink()
    require(_reference(recipient) == trusted, "Unexpected recipient change")
    missing = recipient / "café"
    missing.unlink()
    detect("missing", missing.name)
    with missing.open("xb") as stream:
        stream.write(SAMPLE[missing.name])
    damaged = recipient / "brief final.txt"
    require(_reference(recipient) == trusted, "Unexpected recipient change")
    damaged.write_bytes(b"damaged\n")
    detect("changed", damaged.name)
    require(_regular(manifest) and manifest.read_bytes() == trusted, "Manifest changed before recovery")
    _restore(source, recipient, trusted, check)
    invoke("verify", recipient)
    require(_regular(manifest) and manifest.stat().st_ino == original and manifest.read_bytes() == trusted,
            "Original transfer evidence changed")
    require(_reference(recipient) == _reference(source) == trusted, "Restored handoff differs")
    require(script.read_bytes() == files["seal.py"], "Staged application changed")
    return {"files": len(SAMPLE), "lost_response": True, "extra": True, "missing": True,
            "changed": True, "restorations": 1, "interop": True, "handoff": True,
            "clean-start": True, "launch": True, "recovery": True, "persistence": True, "denial": True}
