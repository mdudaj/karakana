"""Prove ancestry locally and exercise only the packaged, matching roster fixture."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ..contract import _require
from ..preview import runner
from ..preview.controller import GUIDANCE, JOURNEYS


def _git(root, *args):
    try:
        return subprocess.run(["git", "--no-replace-objects", *args], cwd=root, check=True,
                              capture_output=True, timeout=30).stdout
    except subprocess.SubprocessError:
        raise ValueError("Fetch the reviewed base and head and check their ancestry") from None


def tree(root, base, head):
    _git(root, "merge-base", "--is-ancestor", base, head)
    return _git(root, "rev-parse", "--verify", head + "^{tree}").decode().strip()


def verify(root, tree_id):
    # The server is executable. Never import code downloaded from an arbitrary PR.
    files = runner.assets()
    for name in ("roster.py", "page.html"):
        content = _git(root, "show", f"{tree_id}:karakana/campaigns/delivery/preview/{name}")
        _require(files[name] == content, "Install the reviewed roster package for the target tree")
        files[name] = content
    context = {k: GUIDANCE[k][1] for k in ("policy", "import")}
    with TemporaryDirectory(prefix="karakana-combined-") as work:
        result = runner.exercise(Path(work), files, context)
    _require(result == JOURNEYS | dict.fromkeys(
        ("handoff", "denial", "clean-start", "launch", "recovery", "persistence"), True),
        "Combined roster journey failed")
    return result
