"""Read bounded JSON snapshots and local controller messages."""

import json


def _unique(pairs):
    obj = {}
    for name, value in pairs:
        if name in obj:
            raise ValueError("Duplicate JSON field")
        obj[name] = value
    return obj


def load_input(path):
    if not path.is_file():
        raise ValueError("Expected a regular JSON file")
    with path.open("rb") as stream:
        data = stream.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError("Input exceeds 2 MB")
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
