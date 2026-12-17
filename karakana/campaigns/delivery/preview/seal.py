"""Create or verify a GNU SHA-256 manifest of a static document folder."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_name(name):
    require(name != "-", "Rename the top-level file named - to avoid reading standard input.")
    require(name and not any(c in name for c in "\\\r\n\x00") and
            not any(part in ("", ".", "..") for part in name.split("/")) and
            all(c.isprintable() for c in name), "Use printable relative names without backslashes.")


def inventory(root):
    entries = {}
    pending = [root]
    while pending:
        for entry in pending.pop().iterdir():
            name = entry.relative_to(root).as_posix()
            safe_name(name)
            mode = entry.lstat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(entry)
                continue
            require(stat.S_ISREG(mode), "Remove links and special files before scanning.")
            with entry.open("rb") as stream:
                entries[name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return entries


def read_manifest(path):
    require(stat.S_ISREG(path.lstat().st_mode), "Choose a regular manifest file.")
    data = path.read_bytes().decode("utf-8")
    require(data.endswith("\n"), "Expected a nonempty manifest with LF line endings.")
    result = {}
    for line in data[:-1].split("\n"):
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        require(match, "Expected a SHA-256 digest, two spaces and a relative filename.")
        digest, name = match.groups()
        safe_name(name)
        require(name not in result, "Remove duplicate manifest entries.")
        result[name] = digest
    return result


def create(path, entries):
    require(entries, "Choose a folder containing files.")
    payload = "".join(f"{entries[name]}  {name}\n" for name in sorted(entries)).encode()
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                require(stat.S_ISREG(path.lstat().st_mode) and path.read_bytes() == payload,
                        "Destination exists and differs. Use a new manifest path.")
        finally:
            temporary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog="Keep the trusted manifest outside the folder. Exit 0 for success, 1 for differences, 2 for invalid input.")
    parser.add_argument("action", choices=("create", "verify"), help="create a manifest or verify an exact file set")
    parser.add_argument("directory", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    try:
        root = args.directory.resolve(strict=True)
        require(args.directory.absolute() == root and root.is_dir(), "Use a real directory without links or '..'.")
        path = args.manifest.absolute()
        require(path.parent.resolve(strict=True) == path.parent and not path.is_relative_to(root),
                "Use an existing directory outside the source without links or '..'.")
        actual = inventory(root)
        if args.action == "create":
            create(path, actual)
        else:
            expected = read_manifest(path)
            missing = expected.keys() - actual.keys()
            extra = actual.keys() - expected.keys()
            changed = {n for n in actual.keys() & expected.keys() if actual[n] != expected[n]}
            if missing or extra or changed:
                for category, names in (("missing", missing), ("extra", extra), ("changed", changed)):
                    for name in sorted(names):
                        print(f"{category}  {name}", file=sys.stderr)
                return 1
        print(f"{args.action} OK  {len(actual)} files")
        return 0
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"Cannot {args.action}. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
