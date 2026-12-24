import json

import pytest
from typer.testing import CliRunner

from karakana.campaigns.commands import app
from karakana.safety.recovery import CHECKS, recovery_decision


def sample(**changes):
    data = dict.fromkeys(CHECKS, True)
    data.update(environment="disposable", action="interrupt", plan="a"*64, reviewed_plan="a"*64)
    return {**data, **changes}


@pytest.mark.parametrize("action", ["interrupt", "restore", "restart", "observe"])
def test_only_delegated_development_continues(action):
    assert recovery_decision(sample(action=action))["state"] == "continue"
    assert recovery_decision(sample(action=action, environment="production"))["state"] == "escalate"
    assert recovery_decision(sample(action=action, environment="staging"))["state"] == "controlled"
    preview = recovery_decision(sample(action=action, environment="preview"))
    assert preview["state"] == ("continue" if action in ("observe", "restart") else "isolate")
    assert recovery_decision(sample(environment="preview", action=action, preserve_data=False))["state"] == "isolate"


@pytest.mark.parametrize("change", [
    {"delegated": False}, {"owned": False}, {"isolated": False}, {"synthetic": False},
    {"fresh": False}, {"recovery_ready": False}, {"bounded": False}, {"reconciled": False},
    {"reviewed_plan": "b"*64},
])
def test_controls(change):
    assert recovery_decision(sample(**change))["state"] != "continue"


@pytest.mark.parametrize("data", [sample(owned=1), sample(environment="dev"), sample(plan="x"),
                                  sample(foo=3), sample(action="delete"), {}, None])
def test_closed_input(data):
    with pytest.raises(ValueError):
        recovery_decision(data)


def test_cli(tmp_path):
    runner = CliRunner()
    source = tmp_path / "test.json"
    for raw, code in [(json.dumps(sample()), 0), (json.dumps(sample(fresh=False)), 2),
                      ('{"owned":false,' + json.dumps(sample())[1:], 1), (" " * 8193, 1)]:
        source.write_text(raw)
        assert runner.invoke(app, ["recovery", str(source)]).exit_code == code
