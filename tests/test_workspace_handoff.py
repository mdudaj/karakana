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
    groups.issue([
        {"project": "karakana", "id": "page", "title": "Page design review", "mode": "research",
         "checklist": {"roles": "Verified list and detail actors"}}
    ])
    evidence = tmp_path / "proof.md"
    evidence.write_text("Sample role proof.", encoding="utf-8")
    groups.complete("karakana", "page", {"roles": str(evidence)}, reviewed=True)

    _, path = write_workspace_handoff(tmp_path, workspace, status, "karakana")

    markdown = path.read_text(encoding="utf-8")
    assert "page" in markdown and "1 completed work group" in markdown
    assert "Page design review" not in markdown
    assert "Verified list and detail actors" not in markdown
    assert "proof.md" not in markdown
    import json
    portable = json.loads((path.parent / "handoff.json").read_text(encoding="utf-8"))
    assert set(portable["completion_notices"][0]) == {"project", "id", "mode", "completed_at", "state"}
