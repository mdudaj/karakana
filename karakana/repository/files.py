"""Bounded local repository paths. No project plugins or commands."""

import json
import os
from pathlib import Path
import re


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,62}", value),
            "Use an identifier starting with a letter and containing letters, digits or underscores")
    return value


def relative(value):
    require(isinstance(value, str) and value and "\\" not in value and value.isprintable()
            and not Path(value).is_absolute() and all(p not in ("", ".", "..") for p in value.split("/")),
            "Use a normalized repository-relative path without traversal")
    return Path(value)


def local(root, name):
    path = root / relative(name)
    require(path.resolve() == path, f"Remove the symbolic link at {name}")
    return path


def inventory(directory, suffix, *, ignore_case=False):
    require(directory.is_dir(), "Select an existing directory for the protected scope")

    def fail(error):
        raise error

    files = []
    for base, folders, names in os.walk(directory, onerror=fail):
        for item in folders + names:
            path = Path(base) / item
            require(not path.is_symlink(), "Linked paths are unsupported within a protected root")
        for item in names:
            if (item.lower() if ignore_case else item).endswith(suffix):
                path = Path(base) / item
                require(path.is_file(), "Expected a regular file in the protected root")
                files.append(relative(path.relative_to(directory).as_posix()).as_posix())
                require(len(files) <= 5000, "Select a smaller protected root")
    return sorted(files)


def encode(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
