"""Schemas for durable session handoff artifacts."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from karakana.handoffs.redaction import redact_handoff_text
from karakana.traces.schemas import redact_value


@dataclass
class HandoffArtifact:
    handoff_id: str
    created_at: str
    updated_at: str
    workspace: str | None
    project: str
    skillpack: str
    current_milestone: str
    purpose: str
    source_artifacts: list[str] = field(default_factory=list)
    state_summary: str = ""
    decisions: list[str] = field(default_factory=list)
    open_findings: list[str] = field(default_factory=list)
    inspect_first: list[str] = field(default_factory=list)
    do_not_reread: list[str] = field(default_factory=list)
    reference_artifacts: list[str] = field(default_factory=list)
    okf_concepts_loaded: list[str] = field(default_factory=list)
    okf_concepts_changed: list[str] = field(default_factory=list)
    suggested_skills: list[str] = field(default_factory=list)
    exact_next_action: str = ""
    safety_constraints: list[str] = field(default_factory=list)
    return_handoff_expected: bool = True
    staleness_notes: list[str] = field(default_factory=list)
    notes_for_fresh_agent: list[str] = field(default_factory=list)
    recovered: bool = False
    previous_handoff_id: str | None = None
    warnings: list[str] = field(default_factory=list)
    continuation: dict[str, Any] = field(default_factory=dict)
    next_task_brief: str = ""

    def __post_init__(self) -> None:
        self.continuation = _redact_continuation(self.continuation)
        self.current_milestone = redact_handoff_text(self.current_milestone)
        self.purpose = redact_handoff_text(self.purpose)
        self.state_summary = redact_handoff_text(self.state_summary)
        self.exact_next_action = redact_handoff_text(self.exact_next_action)
        self.next_task_brief = redact_handoff_text(self.next_task_brief)
        for name in (
            "source_artifacts", "decisions", "open_findings", "inspect_first", "do_not_reread",
            "reference_artifacts", "okf_concepts_loaded", "okf_concepts_changed", "suggested_skills",
            "safety_constraints", "staleness_notes", "notes_for_fresh_agent", "warnings",
        ):
            setattr(self, name, [redact_handoff_text(item) for item in getattr(self, name)])

    @property
    def completion_notices(self) -> list:
        from karakana.campaigns.completions import notice_snapshot
        notices = self.continuation.get("completion_notices", [])
        return [snapshot for item in notices if (snapshot := notice_snapshot(item, self.project))] if isinstance(notices, list) else []

    @completion_notices.setter
    def completion_notices(self, notices: list) -> None:
        self.continuation["completion_notices"] = _redact_continuation(notices)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if "completion_notices" in data["continuation"]:
            data["continuation"]["completion_notices"] = self.completion_notices
        return redact_value(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HandoffArtifact":
        artifact = cls(**data)
        if "completion_notices" in artifact.continuation:
            artifact.completion_notices = artifact.completion_notices
        return artifact


@dataclass(frozen=True)
class HandoffDoctorReport:
    project: str
    handoff_id: str | None
    status: str
    checks: dict[str, bool]
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return redact_value(asdict(self))


def _redact_continuation(value: Any) -> Any:
    if isinstance(value, str):
        return redact_handoff_text(value)
    if isinstance(value, dict):
        return {key: _redact_continuation(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact_continuation(item) for item in value]
    return value
