"""Independent black-box exercise. Use GNU tools for the expected manifest."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def run(*args, cwd, code=0):
    proc = subprocess.run(args, cwd=cwd, capture_output=True, timeout=12)
    if proc.returncode != code or (code and not proc.stderr):
        raise AssertionError((args, proc.returncode, code, proc.stdout, proc.stderr))
    return proc.stdout


def sample(folder):
    folder.mkdir()
    contents = {"draft/brief final.txt": b"Ready\n", "empty": b"", ".notes": b"internal",
                "マップ.txt": "héllo".encode(), "a.bin": bytes(range(256)) * 5000, "-data": b"one"}
    for name, data in contents.items():
        path = folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    return contents


def oracle(folder):
    paths = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    return run("sha256sum", "--", *paths, cwd=folder)


def baseline(folder, manifest):
    manifest.write_bytes(oracle(folder))
    run("sha256sum", "--strict", "--check", manifest, cwd=folder)
    extra = folder / "unlisted"
    extra.write_bytes(b"added")
    run("sha256sum", "--strict", "--check", manifest, cwd=folder)
    extra.unlink()
    return "GNU accepts an extra file"


def exercise(script, root):
    folder, output = root / "sender", root / "trusted"
    contents = sample(folder)
    result = {"baseline": baseline(folder, output)}
    expected = output.read_bytes()
    prefix = (sys.executable, "-I", script)

    def cli(action, directory=folder, target=output, code=0):
        return run(*prefix, action, directory, target, cwd=root, code=code)

    help_text = run(*prefix, "--help", cwd=root)
    assert b"create" in help_text and b"verify" in help_text
    cli("verify")
    output.unlink()
    cli("create")
    assert output.read_bytes() == expected
    run("sha256sum", "--strict", "--check", output, cwd=folder)
    cli("verify")
    original = output.stat()
    os.utime(folder / "a.bin", (5, 5))
    cli("create")
    assert output.stat().st_ino == original.st_ino and output.read_bytes() == expected
    result.update(gnu_interop=True, files=len(contents), retry=True)
    extra = folder / "unlisted"
    extra.write_bytes(b"added")
    cli("verify", code=1)
    extra.unlink()
    target = folder / "-data"
    target.write_bytes(b"two")
    cli("verify", code=1)
    cli("create", code=2)
    target.unlink()
    cli("verify", code=1)
    target.write_bytes(contents["-data"])
    cli("verify")
    assert output.read_bytes() == expected
    result["extra_changed_missing"] = True
    empty = root / "empty"
    empty.mkdir()
    cli("create", empty, root / "absent", 2)
    cli("create", folder, folder / "inside", 2)
    for invalid in (b"", b"junk", expected * 2, b"0" * 64 + b"  ../escape\n"):
        candidate = root / "malformed"
        candidate.write_bytes(invalid)
        cli("verify", folder, candidate, 2)
    new = root / "new"
    for kind in ("link", "pipe"):
        if kind == "link":
            extra.symlink_to(output)
        else:
            os.mkfifo(extra)
        cli("create", folder, new, 2)
        assert not new.exists()
        extra.unlink()
    new.symlink_to(output)
    cli("create", folder, new, 2)
    cli("verify", folder, new, 2)
    new.unlink()
    assert oracle(folder) == expected
    result["refusals"] = True
    before = set(root.iterdir())
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: cli("create", folder, new), range(4)))
    assert set(root.iterdir()) - before == {new} and new.read_bytes() == expected
    result["concurrent_senders"] = 4
    return result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        if sys.argv[1:] == ["--baseline"]:
            path = Path(work) / "source"
            sample(path)
            print(baseline(path, Path(work) / "manifest"))
        else:
            script = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).with_name("seal.py").resolve()
            print(json.dumps(exercise(script, Path(work)), sort_keys=True))
