"""Local BrowserAct diagnostics; never create a browser or install tools.

A CLI version is only evidence that the executable answers. The executor must
read the actual runtime guide, observe the correct session, and obtain any
required confirmation before browser interaction.
"""
import argparse
import json
import re
import shutil
import subprocess
from autopilot.browseract_download import recover_download_evidence
from autopilot.browseract_executor import discover_existing, ExecutorError

_GUIDE = ["browser-act", "get-skills", "core", "--skill-version", "2.0.2"]
_VERSION = re.compile(r"(?:browser-act(?:-cli)?[ \t]+)?v?[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:[-+][A-Za-z0-9.-]+)?")


def preflight(*, authorized, check_version=False):
    """Report observed local tools; optional version check is explicitly gated."""
    if type(authorized) is not bool or type(check_version) is not bool:
        raise ValueError("Invalid preflight flags")
    if not authorized:
        return {"action": "BLOCKED"}
    cli = shutil.which("browser-act")
    result = {"cliAvailable": bool(cli), "versionVerified": False,
              "ffmpegAvailable": bool(shutil.which("ffmpeg")),
              "ffprobeAvailable": bool(shutil.which("ffprobe")),
              "sessionVerified": False, "browserControlVerified": False,
              "exportVerified": False}
    if not cli:
        return {**result, "action": "CLI_MISSING"}
    if not check_version:
        return {**result, "action": "CHECK_CLI_VERSION"}
    try:
        version = subprocess.run([cli, "--version"], check=True, timeout=5,
                         capture_output=True, text=True, errors="replace").stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return {**result, "action": "CLI_VERSION_FAILED"}
    if len(version) > 128 or not _VERSION.fullmatch(version):
        return {**result, "action": "CLI_VERSION_UNRECOGNIZED"}
    return {**result, "versionVerified": True, "version": version,
            "action": "READ_RUNTIME_GUIDE", "guideCommand": list(_GUIDE)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("preflight", help="Inspect local executable availability")
    check.add_argument("--check-version", action="store_true")
    verify = commands.add_parser("verify-transfer", help="Verify existing local transfer evidence")
    verify.add_argument("--task-id", required=True)
    verify.add_argument("--guid", required=True)
    verify.add_argument("--transfer-dir", required=True)
    discovery = commands.add_parser("discover", help="List existing browsers, sessions or tabs")
    discovery.add_argument("--kind", required=True, choices=("browsers", "sessions", "tabs"))
    discovery.add_argument("--session")
    discovery.add_argument("--guide-verified", action="store_true")
    discovery.add_argument("--within-budget", action="store_true")
    discovery.add_argument("--show-private", action="store_true")
    discovery.add_argument("--budget-seconds", type=int, default=10)
    for p in (check, verify, discovery):
        p.add_argument("--authorized", action="store_true",
                       help="Explicitly confirm authorization for this local operation")
    args = parser.parse_args()
    if args.command == "preflight":
        result = preflight(authorized=args.authorized, check_version=args.check_version)
    elif args.command == "discover":
        try:
            result = discover_existing(kind=args.kind, session=args.session,
                        authorized=args.authorized, within_budget=args.within_budget,
                        guide_verified=args.guide_verified, show_private=args.show_private,
                        budget_seconds=args.budget_seconds)
        except (ValueError, ExecutorError):
            parser.exit(1, "Local discovery unavailable or not authorized; inspect local preflight.\n")
    else:
        result = recover_download_evidence(args.task_id, selected_guid=args.guid,
                    transfer_dir=args.transfer_dir, authorized=args.authorized, within_budget=True)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
