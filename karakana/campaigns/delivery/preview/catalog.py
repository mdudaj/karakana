"""Only reviewed Python definitions may select a Preview implementation."""

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import sys
from types import ModuleType

from ...manifest import digest
from . import offline, runner


_MODULE_CODE = sys._getframe().f_code


@lru_cache(maxsize=12)
def _verified_source(code, source):
    """A timestamp-valid .pyc can still represent different source bytes."""
    try:
        matches = code == compile(source, code.co_filename, "exec", dont_inherit=True)
    except (ValueError, SyntaxError):
        matches = False
    runner.require(matches, "Preview observer source differs from executing code. Reload a clean checkout.")
    return sha256(source).hexdigest()


@dataclass(frozen=True)
class Capability:
    name: str
    policy: str
    products: tuple[str, ...]
    observer: ModuleType
    guidance: dict
    journeys: dict
    recovery: str

    def inputs(self, checkout):
        package = Path(__file__).resolve().parent
        local = checkout / "karakana/campaigns/delivery/preview"

        def read(name):
            path = package / name
            runner.require(path.is_file() and path.resolve() == path, "Expected regular Preview inputs")
            data = path.read_bytes()
            if (checkout / "karakana").exists():
                other = local / name
                runner.require(other.is_file() and other.resolve() == other and other.read_bytes() == data,
                               "Installed Preview differs from checkout. Run python -m karakana from its root.")
            return data

        files = {name: read(name) for name in self.products}
        if self.observer is runner:
            files.update({"invalid.csv": runner.sample(True), "corrected.csv": runner.sample(False)})
        from . import controller, progress, supervisor

        observers = {"progress.py": progress._MODULE_CODE, "supervisor.py": supervisor._MODULE_CODE,
                     "controller.py": controller._MODULE_CODE, "catalog.py": _MODULE_CODE,
                     "runner.py": runner._MODULE_CODE, Path(self.observer.__file__).name: self.observer._MODULE_CODE}
        product = digest({name: sha256(data).hexdigest() for name, data in files.items()})
        verifier = digest(dict(name=self.name, policy=self.policy, guidance=self.guidance,
                               journeys=self.journeys, recovery=self.recovery,
                               sources={name: _verified_source(code, read(name)) for name, code in observers.items()}))
        return files, product, verifier


ROSTER = Capability(
    "roster", "roster-v1", ("roster.py", "page.html"), runner,
    {"policy": ("mandatory", "Use the isolated roster only. Never publish or deploy."),
     "import": ("roster", '{"invalid":"/invalid.csv","valid":"/corrected.csv"}'),
     "release": ("release", "Check deployment health and rollback authority before rollout."),
     "review": ("integration", "Match the current pull request head and target before integration.")},
    {"invalid": 0, "corrected": 11, "restart": 11, "retry": 11, "audit": 1,
     "lost_response": True, "conflict": True},
    "Verify stored records after interruption and replay the original import key once.",
)
OFFLINE = Capability(
    "offline-handoff", "handoff-v1", ("seal.py",), offline,
    {"policy": ("mandatory", "Use only disposable local files. Never publish or deploy."),
     "transfer": ("offline-handoff", "Check the exact file set and the trusted manifest."),
     "archive": ("archive", "Do not promote a local result to an external release.")},
    {"files": 4, "lost_response": True, "extra": True, "missing": True,
     "changed": True, "restorations": 1, "interop": True},
    "Confirm the original manifest and restore one known damaged fixture from the verified sender.",
)
CAPABILITIES = {item.name: item for item in (ROSTER, OFFLINE)}


def current(target, checkout):
    try:
        spec = CAPABILITIES[target["project"]]
        _, product, verifier = spec.inputs(checkout)
        return (target["head"], target["base"], target["policy"]) == (product, verifier, spec.policy)
    except (KeyError, OSError, RuntimeError):
        return False
