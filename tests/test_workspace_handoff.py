from hashlib import sha256
import json
from pathlib import Path

from karakana.workspaces.handoff import write_workspace_handoff
from karakana.workspaces.loader import WorkspaceLoader
from karakana.workspaces.status import collect_workspace_status


def test_workspace_handoff_writes_artifacts(tmp_path):
    workspace = WorkspaceLoader(Path.cwd()).load("default")
    status = collect_workspace_status(Path.cwd(), workspace, project_id="karakana")

    handoff_id, path = write_workspace_handoff(tmp_path, workspace, status, "karakana")

    assert handoff_id
    assert path.exists()
    assert "Workspace Project Handoff" in path.read_text(encoding="utf-8")


def test_workspace_handoff_lists_its_project_notices(tmp_path):
    from karakana.campaigns.completions import WorkGroupStore

    workspace = WorkspaceLoader(Path.cwd()).load("default")
    status = collect_workspace_status(Path.cwd(), workspace, project_id="karakana")
    groups = WorkGroupStore(tmp_path)
    group = {"project": "karakana", "id": "page", "title": "Page design review", "mode": "research",
             "lead": "dot", "task_ref": "CLOUD-001", "workers": ["producer"], "reviewer": "reviewer",
             "checklist": {"roles": "Verified list and detail actors"}}
    groups.issue([group, {**group, "id": "blocked-page"}, {**group, "project": "other", "id": "other-page"}])
    for project, group_id in [("karakana", "blocked-page"), ("other", "other-page")]:
        groups.open_attention(project, group_id, "decision", reason="Private reason", owner="private-owner",
                              next_action="Private action", reference="private-reference")

    evidence = tmp_path / "proof.md"
    evidence.write_text("Sample role proof.", encoding="utf-8")
    groups.complete("karakana", "page", {
        "roles": {"path": str(evidence), "sha256": sha256(evidence.read_bytes()).hexdigest()},
    }, reviewer="reviewer", reviewed=True)

    _, path = write_workspace_handoff(tmp_path, workspace, status, "karakana")

    markdown = path.read_text(encoding="utf-8")
    assert "page" in markdown and "1 completed work group" in markdown
    assert "Page design review" not in markdown
    assert "Verified list and detail actors" not in markdown
    assert "proof.md" not in markdown
    portable = json.loads((path.parent / "handoff.json").read_text(encoding="utf-8"))
    notices = {item["id"]: item for item in portable["completion_notices"]}
    assert set(notices["page"]) == {"project", "id", "mode", "completed_at", "state"}
    assert set(notices["blocked-page"]) == {"project", "id", "mode", "opened_at", "state"}
    assert notices["blocked-page"]["state"] == "needs_attention"
    assert "blocked-page" in markdown and "needs attention" in markdown
    for private in ("Private reason", "private-owner", "Private action", "private-reference", "other-page"):
        assert private not in markdown and private not in json.dumps(portable)
