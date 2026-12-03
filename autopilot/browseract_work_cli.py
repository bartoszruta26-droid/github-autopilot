"""Local JSON request runner for the authorized BrowserAct Work executor.

No network/CLI access at import time. Never use an untrusted request as a grant
of authority. Only the local trusted executor may create a private request.
"""
import argparse
import json
from pathlib import Path
import re
import sys
import subprocess

from autopilot.browser_audio import _open_regular, _unique_pairs
from autopilot.browseract_executor_work import (
    prepare_work_session, observe_work_state, click_work_control,
    complete_work_download, recover_work_download, probe_work_download, export_work_download,
)

_COMMON = frozenset({"session", "expected_url", "journal_dir", "inbox",
    "observed_job_id", "observed_response_id", "observed_head", "observed_revision",
    "scope_authorized", "host", "browser_control", "export_available",
    "platform_confirmation_required", "within_budget"})
_BROWSER = frozenset({"session_matches", "guide_verified", "exclusive_session"})
_DOWNLOAD = frozenset({"download_action", "download_completed", "file_correlated",
    "filename", "expected_bytes", "expected_sha256"})


def _fields(value, required, optional=()):
    if (not isinstance(value, dict) or not set(required) <= set(value)
            or set(value) - set(required) - set(optional)):
        raise ValueError("Unexpected or missing local request fields")


def read_request(path):
    with _open_regular(Path(path)) as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Local request exceeds limit")
    return json.loads(raw, object_pairs_hook=_unique_pairs)


def execute_request(request, *, show_state=False):
    if type(show_state) is not bool:
        raise ValueError("Invalid state display choice")
    _fields(request, {"command", "packet", "context", "parameters"})
    command, packet, context, params = (request[k] for k in
        ("command", "packet", "context", "parameters"))
    if command not in ("prepare", "observe", "click", "probe", "record", "recover", "export", "recover-export"):
        raise ValueError("Unknown local operation")
    _fields(packet, {"taskId", "operationKey", "revision", "head", "scope", "phase",
                     "escalations", "jobId", "responseId"})
    _fields(context, _COMMON | (_BROWSER if command in ("prepare", "observe", "click") else set()))
    if show_state and command != "observe":
        raise ValueError("Raw state display only applies to observe")
    if command == "prepare":
        _fields(params, set())
        return prepare_work_session(packet, **context)
    if command == "observe":
        _fields(params, set(), {"budget_seconds"})
        result = observe_work_state(packet, **context, **params)
        return result if show_state else {"stateSha256": result["stateSha256"],
                                           "stateHidden": True}
    if command == "click":
        _fields(params, {"state_sha256", "action", "index", "label"}, {"budget_seconds"})
        sha = params["state_sha256"]
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha):
            raise ValueError("Invalid state fingerprint")
        snapshot = {"session": context["session"], "url": context["expected_url"], "stateSha256": sha}
        return click_work_control(packet, snapshot, **context,
                                  **{k: v for k, v in params.items() if k != "state_sha256"})
    if command == "probe":
        _fields(params, _DOWNLOAD - {"expected_sha256"})
        return probe_work_download(packet, **context, **params)
    if command in ("export", "recover-export"):
        _fields(params, _DOWNLOAD | {"output_dir", "stem", "output_authorized"},
                {"formats", "bits", "rate", "budget_seconds"} |
                ({"expected_bwe"} if command == "recover-export" else {"bwe"}))
        return export_work_download(packet, **context, **params, recover=command == "recover-export")
    _fields(params, _DOWNLOAD, {"budget_seconds"} if command == "recover" else ())
    operation = complete_work_download if command == "record" else recover_work_download
    return operation(packet, **context, **params)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path, help="Trusted private local JSON")
    parser.add_argument("--show-state", action="store_true", help="Display private raw state locally")
    args = parser.parse_args(argv)
    try:
        result = execute_request(read_request(args.request), show_state=args.show_state)
    except (ValueError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        # Do not echo arbitrary request content, browser output, paths or exceptions.
        if isinstance(exc, PermissionError):
            code = "PERMISSION_REQUIRED"
        elif isinstance(exc, FileExistsError):
            code = "RECONCILE_EXISTING"
        elif isinstance(exc, FileNotFoundError):
            code = "LOCAL_INPUT_MISSING"
        elif isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
            code = "TIMEOUT"
        elif isinstance(exc, (ValueError, TypeError)):
            code = "INVALID_REQUEST_OR_EVIDENCE"
        elif isinstance(exc, OSError):
            code = "LOCAL_IO_FAILED"
        else:
            code = "EXECUTION_UNCERTAIN"
        print(json.dumps({"action": "LOCAL_OPERATION_FAILED", "code": code,
                          "reconcileRequired": True}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
