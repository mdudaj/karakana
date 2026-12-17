"""Inspect reviewed Markdown entry points without running examples or opening arbitrary targets."""

from functools import lru_cache
from pathlib import PurePosixPath
import posixpath
import re
import shlex
from urllib.parse import unquote

from ...content_profiles.reader import parser
from ..diagnostics.events import FAULTS
from . import INDEX, local_file

MAP = "ARCHITECTURE.md"
ENTRIES = ("AGENTS.md", "README.md", "ubongo/projects/karakana/architecture.md")
PILOT, UPGRADE, DIAGNOSIS, MAINTENANCE = (
    "docs/delivery/2026-12-17-" + name + ".md"
    for name in ("harness-engineering", "h3-behavior", "h4-runtime-visibility", "h5-maintenance")
)
GUIDES = (PILOT, UPGRADE, DIAGNOSIS, MAINTENANCE, "docs/delivery/2026-12-17-h6-capability-preview.md",
          "docs/delivery/2026-12-17-h7-preview-recovery.md", "docs/delivery/2026-12-17-h8-integration-recovery.md",
          "docs/delivery/2026-12-17-h9-delivery-orchestration.md")
READINESS = "karakana/campaigns/delivery/readiness.py"
PREFIX = re.compile(r"^(?:python(?:3(?:\.\d+)?)?\s+-m\s+)?karakana\s+harness\b")
REQUIRED = {
    MAP: {"explain", "check", "diagnose", "trace", "maintain"},
    "README.md": {"explain", "check", "diagnose", "maintain"},
    PILOT: {"explain", "check"}, UPGRADE: {"explain", "check"},
    DIAGNOSIS: {"diagnose", "trace"}, MAINTENANCE: {"maintain"},
}


def example(root, commands, text):
    """Parse arguments against the registered interface. Never invoke a command."""
    try:
        name, *args = shlex.split(text)
        if name == "--help" and not args:
            return "help"
        if name not in commands:
            return None
        if "--help" in args:
            return "help" if args == ["--help"] else None
        with commands[name].make_context(name, args) as ctx:
            values = ctx.params
    except Exception:
        # Typer parser errors can include the original input. Keep it out of reports.
        return None
    path = values.get("path")
    if path and (values.get("changed") or PurePosixPath(path).is_absolute() or not local_file(root, path)):
        return None
    if values.get("base") and not values.get("changed"):
        return None
    if values.get("fault") and values["fault"] not in FAULTS:
        return None
    if sum(values.get(k) is not None for k in ("fault", "reproduce", "verify")) > 1:
        return None
    return name


def documents(root, commands, report):
    md = parser()

    @lru_cache(None)
    def tokens(path):
        if not local_file(root, path):
            return []
        try:
            return md.parse((root / path).read_text(encoding="utf-8"))
        except (UnicodeError, OSError):
            return []

    def has_anchor(path, anchor):
        # The mapped operator guides use simple, unique Markdown headings.
        items = tokens(path)
        return any(re.sub(r"[^\w -]", "", items[i+1].content.lower()).replace(" ", "-") == anchor
                   for i, item in enumerate(items) if item.type == "heading_open")

    for path in (*ENTRIES, MAP, *GUIDES):
        items = tokens(path)
        if not items:
            report("document", path, "Missing or unreadable engineering guidance.",
                   "Restore this Markdown file in the checkout.")
            continue
        links, seen = set(), set()
        for token in items:
            line = token.map[0] + 1 if token.map else 1
            examples = []
            if token.type == "fence":
                examples.extend((line+i, s.strip()) for i, s in enumerate(token.content.splitlines(), 1))
            for child in token.children or []:
                if child.type == "code_inline":
                    examples.append((line, child.content))
                if child.type != "link_open":
                    continue
                href = unquote(child.attrGet("href") or "")
                if href.startswith(("https://", "http://", "mailto:")):
                    continue
                name, _, anchor = href.partition("#")
                target = posixpath.normpath(posixpath.join(posixpath.dirname(path), name)) if name else path
                if path in ENTRIES and target != MAP:
                    continue
                links.add(target)
                if PurePosixPath(target).is_absolute() or target.startswith("../") or not local_file(root, target):
                    report("link", path, "Broken local reference.", "Link to an existing checkout file.", line)
                elif anchor and target in (MAP, *GUIDES) and not has_anchor(target, anchor):
                    report("anchor", path, "Missing guide heading.", "Restore the heading or update its link.", line)
            if path in REQUIRED:
                for number, text in examples:
                    prefix = PREFIX.match(text)
                    if not prefix:
                        continue
                    name = example(root, commands, text[prefix.end():])
                    if name:
                        seen.add(name)
                    else:
                        report("command", path, "Invalid harness example.",
                               "Check the command, arguments and paths against karakana harness --help.", number)
        required = {MAP} if path in ENTRIES else ({*GUIDES, INDEX, READINESS} if path == MAP else set())
        for target in sorted(required - links):
            report("navigation", path, f"Missing link to {target}.", "Restore the Markdown link.")
        for name in sorted(REQUIRED.get(path, set()) - seen):
            report("example", path, f"Missing working example for karakana harness {name}.",
                   "Restore an inline or fenced example using the registered interface.")
