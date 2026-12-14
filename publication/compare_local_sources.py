"""Compare two local plugin source trees; never publish or modify either tree.

Run as python -m publication.compare_local_sources EXPECTED OBSERVED.
The result is a local observation, not authenticated release evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path

from publication.prepare_private import _source_inventory, _manifest_pair
from publication.inventory_comparison import compare_inventories


def compare_sources(expected, observed):
    left = _source_inventory(Path(expected))
    right = _source_inventory(Path(observed))
    left_manifest, _ = _manifest_pair(left)
    right_manifest, _ = _manifest_pair(right)
    if left_manifest["name"] != right_manifest["name"]:
        raise ValueError("Plugin names do not match")
    def digests(files):
        return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    result = compare_inventories(digests(left), digests(right))
    return {**result, "scope": "LOCAL_SOURCE_TREES_ONLY",
            "expectedVersion": left_manifest["version"],
            "observedVersion": right_manifest["version"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected", type=Path)
    parser.add_argument("observed", type=Path)
    args = parser.parse_args(argv)
    try:
        result = compare_sources(args.expected, args.observed)
    except (OSError, ValueError):
        print(json.dumps({"scope": "LOCAL_SOURCE_TREES_ONLY", "result": "INVALID_SOURCE"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["identical"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
