"""Check indexed Markdown and its local references without running generators."""

from functools import lru_cache
import posixpath
import re
from urllib.parse import unquote, urlsplit

from ..content_profiles.reader import parser

from .files import inventory, require
from .policy import regular

MARKDOWN = (".md", ".markdown")


def headings(tokens):
    seen = set()
    for i, token in enumerate(tokens):
        if token.type == "inline":
            for child in token.children or []:
                if child.type == "text":
                    seen.update(re.findall(r'<a id="([a-z0-9_-]+)"></a>', child.content))
        if token.type == "heading_open":
            title = "".join(c.content for c in tokens[i + 1].children or []
                            if c.type in ("text", "code_inline"))
            stem = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
            anchor = stem
            count = 0
            while anchor in seen:
                count += 1
                anchor = f"{stem}-{count}"
            seen.add(anchor)
    return seen


def knowledge(policy, report):
    project, root = policy.project, policy.root
    directory = project["document_root"]
    records = set(project["records"])
    components = {}
    for component in policy.components.values():
        name = component["record"]
        if name in records:
            report("CONFLICT", name, "Contract indexed twice.", "Index the contract only through its component.")
        components[name] = component
        records.add(name)
    for path in inventory(root / directory, MARKDOWN, ignore_case=True):
        name = directory + "/" + path
        if name not in records:
            records.add(name)
            report("INDEX", name, "Unindexed Markdown.", "Register the document in records or its component.")
    md = parser()

    @lru_cache(maxsize=128)
    def parse(name):
        text = regular(root, name).read_text(encoding="utf-8")
        return text, md.parse(text) if name.lower().endswith(MARKDOWN) else []

    for name in sorted(records):
        try:
            text, tokens = parse(name)
        except (OSError, ValueError, RuntimeError):
            report("RECORD", name, "Missing, linked or unreadable record.", "Restore a local UTF-8 file.")
            continue
        if not text.strip() or re.search(r"\{\{[a-zA-Z0-9_]+\}\}", text):
            report("DRAFT", name, "Empty or unfinished record.", "Complete the draft fields and cite the evidence.")
        if name in components:
            for line in text.splitlines():
                if " · " not in line or not line.startswith(("ID ", "Owner ")):
                    continue
                for field in line.split(" · "):
                    key, _, value = field.partition(" ")
                    if key in ("ID", "Owner") and value.strip() != components[name][key.lower()]:
                        report("CONFLICT", name, f"{key} disagrees with the component policy.",
                               "Reconcile the contract and policy with the component owner.")
        for token in tokens:
            for child in token.children or []:
                if child.type not in ("link_open", "image"):
                    continue
                dest = child.attrGet("href" if child.type == "link_open" else "src") or ""
                try:
                    url = urlsplit(dest)
                    if url.scheme in ("https", "http", "mailto"):
                        continue
                    require(not url.scheme and not url.netloc and dest, "Unsupported reference")
                    path = unquote(url.path)
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name
                    regular(root, target)
                    if url.fragment and target.lower().endswith(MARKDOWN):
                        require(unquote(url.fragment) in headings(parse(target)[1]), "Unknown heading")
                except (ValueError, OSError, RuntimeError):
                    report("LINK", name, f"Broken local reference {dest}.",
                           "Link to a repository file and an existing Markdown heading.",
                           token.map[0] + 1 if token.map else None)

    if "karakana_reference" in project:
        from ..docs.command_reference import reference_errors
        name = project["karakana_reference"]
        require(isinstance(name, str) and name in records, "Index the generated Karakana command reference")
        for reason in reference_errors(regular(root, name)):
            report("GENERATED", name, reason, "Update COMMAND_GROUPS and run karakana docs command-reference --write.")
    return len(records)
