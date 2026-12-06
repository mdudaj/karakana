"""Bounded simulated workers. No model, project commands or network."""

from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from .preflight import preflight
from .store import MAX_WORKERS, CampaignStore, Claim


def simulate(store: CampaignStore, campaign_id: str, blocked: set[str]) -> dict:
    manifest = store.manifest(campaign_id)
    if blocked - {task["id"] for task in manifest["tasks"]}:
        raise ValueError("A simulated blocker must name a task in this campaign.")
    manifest = store.recheck_group(campaign_id)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as workers:
        active = set()
        while True:
            while len(active) < MAX_WORKERS and (claim := store.claim(campaign_id)) is not None:
                active.add(workers.submit(_run, store, manifest, claim, blocked))
            if not active:
                break
            finished, active = wait(active, return_when=FIRST_COMPLETED)
            for worker in finished:
                worker.result()
    return store.status(campaign_id)


def _run(store: CampaignStore, manifest: dict, claim: Claim, blocked: set[str]) -> None:
    result = preflight(store.root, manifest, [claim.task])[0]
    if result["issues"]:
        store.finish(claim, issue="Readiness changed before dispatch. " + " ".join(result["issues"]))
    elif claim.task["id"] in blocked:
        store.finish(claim, issue="The simulation encountered an unexpected prerequisite.")
    else:
        store.finish(claim, checks=dict.fromkeys(claim.task["checklist"], True))
