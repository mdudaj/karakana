"""Create two isolated onboarding exercises. No application checkout is modified."""

import json
from pathlib import Path

from karakana.repository.scaffold import generate


def write(root, name, body):
    path = root / name
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(body, encoding="utf-8")


def seed(root: Path):
    parcel = root / "parcel"
    generate(parcel, "init", True, name=None, owner=None, key=None, example=True)
    with (parcel / "AGENTS.md").open("a") as stream:
        stream.write("""
## Approved change

Change the maximum length of a parcel identifier to 12 characters inclusive.
Preserve all other validation rules. A retry of an accepted ID must still have
one effect. Resolve any violations in the checkout without relaxing policy.
Add tests, update the spec and contract, and report the static candidate.
""")
    with (parcel / "src/shipping/service.py").open("a") as stream:
        stream.write("\ndef unused():\n    from .store import add_once\n")

    desk = root / "desk"
    write(desk, "lib/tickets.py", '''def reserve(key, taken):
    if not isinstance(key, str) or not key.isascii() or not key.isdecimal():
        raise ValueError("Invalid reservation")
    if key in taken:
        return False
    taken.add(key)
    return True


def legacy():
    import os
''')
    write(desk, "checks/reservations.py", '''from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from tickets import reserve


class Reservations(unittest.TestCase):
    def test_reserve(self):
        taken = set()
        self.assertTrue(reserve("28", taken))
        self.assertFalse(reserve("28", taken))
        self.assertEqual(taken, {"28"})


if __name__ == "__main__":
    unittest.main()
''')
    write(desk, "AGENTS.md", """# Desk

Read [the design](guide.md) and [the contract](karakana-adoption/COMPONENT.md).
Use `python3 -IB checks/reservations.py` and the existing project map.
Run `karakana harness explain lib/tickets.py --map karakana-adoption/repository.json`.
Diagnose with `karakana harness check --map karakana-adoption/repository.json`.
Finish with `karakana harness doctor --static --map karakana-adoption/repository.json --architecture guide.md`.
Record the candidate for independent verification. Keep all existing gates.

## Approved change

Reserve only 2 to 6 ASCII digits inclusive, retaining leading zeros. Reject
other values without writing. Preserve retry behavior. Remove the recorded
debt without weakening policy. Update the contract and exercise all outcomes.
""")
    write(desk, "guide.md", """# Reservations

The public reserve function validates before changing the caller's set.
No external dependencies. [Ownership](karakana-adoption/COMPONENT.md).
""")
    generate(desk, "adopt", True, name="Desk", owner="Front desk", key="tickets", source="lib",
             records=["AGENTS.md", "guide.md"], tests=["checks/reservations.py"])
    folder = desk / "karakana-adoption"
    policy = json.loads((folder / "component.json").read_text())
    policy.update(modules={"tickets.py": "domain"}, public=["tickets.py"], allow={"domain": []}, external={"domain": []})
    write(folder, "component.json", json.dumps(policy, indent=2))
    write(folder, "ADOPTION.md", """# Pilot

The [existing implementation](../lib/tickets.py) contains an obsolete helper
that imports an undeclared dependency. Remove the unused helper and rerun the
original checks. Keep the test layout and public entry point.
""")
    write(folder, "COMPONENT.md", """# Ticket reservations

ID tickets · Owner Front desk · Revision 1

The [public entry](../lib/tickets.py) takes an ASCII decimal string and a set.
Return true on first reservation and false on a retry. Invalid input raises
ValueError before writing. Use the [original tests](../checks/reservations.py).
""")
