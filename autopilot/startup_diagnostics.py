"""Read-only classifier of supplied startup observations; no host or network I/O."""
import argparse
import json
from autopilot.bootstrap import _VERSION

_STATUSES = ("unknown", "ok", "failed")
_NATIVE_STATUSES = _STATUSES + ("ok_unversioned",)


def startup_receipt(*, catalog=None, native_read="unknown", native_version=None,
                    package_version=None, github_read="unknown", package_read="unknown"):
    """Keep catalog, instruction read, package metadata/files and GitHub read independent.

    Inputs are caller-supplied observations, not proof of their provenance.
    Neither a package read nor a native instruction read proves execution.
    """
    if catalog is not None and type(catalog) is not bool:
        raise ValueError("Catalog observation must be boolean or unknown")
    if (native_read not in _NATIVE_STATUSES or github_read not in _STATUSES
            or package_read not in _STATUSES):
        raise ValueError("Invalid read observation")
    for value in (native_version, package_version):
        if value is not None and (not isinstance(value, str) or not _VERSION.fullmatch(value)):
            raise ValueError("Expected observed semantic version")
    if (native_read == "ok") != (native_version is not None):
        raise ValueError("Native version requires a versioned successful native read")
    comparison = "unknown"
    if native_version is not None and package_version is not None:
        comparison = "match" if native_version == package_version else "mismatch"
    return {"catalog": catalog, "nativeRead": native_read,
            "nativeVersion": native_version, "packageVersion": package_version,
            "githubRead": github_read, "versionComparison": comparison,
            "packageRead": package_read, "packageReadVerified": package_read == "ok",
            "nativeReadVerified": native_read in ("ok", "ok_unversioned"),
            "nativeActivationVerified": False, "executionVerified": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", choices=("unknown", "yes", "no"), default="unknown")
    parser.add_argument("--native-read", choices=_NATIVE_STATUSES, default="unknown")
    parser.add_argument("--native-version")
    parser.add_argument("--package-version")
    parser.add_argument("--package-read", choices=_STATUSES, default="unknown")
    parser.add_argument("--github-read", choices=_STATUSES, default="unknown")
    args = parser.parse_args(argv)
    try:
        receipt = startup_receipt(catalog={"unknown": None, "yes": True, "no": False}[args.catalog],
                                  native_read=args.native_read, native_version=args.native_version,
                                  package_version=args.package_version, github_read=args.github_read,
                                  package_read=args.package_read)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
