"""Plan the next concrete operation for one canonical code-repair task.

No IO, new queue, authorization, evidence authentication or host execution.
"""
from autopilot.bootstrap import immutable_read_key, _SHA


def plan_code_repair(*, repository, task_id, target_sha, observed_head,
                     scope_authorized, write_authorized, source_paths=(),
                     test_paths=(), read_receipts=(), finding="UNKNOWN",
                     finding_evidence=None, test_plan_evidence=None,
                     pending_write=False, allowed_read_paths=None,
                     allowed_write_paths=None, planned_changed_paths=()):
    """Distinguish metadata, exact source inspection, tests and patch preparation.

    The canonical queue selects task_id. The executor supplies independently
    observed evidence; this function only checks its structure and consistency.
    Receipts describe actual file content reads, not tree or PR metadata.
    """
    repo, _, _ = immutable_read_key(repository, target_sha, "README.md")
    if observed_head is not None:
        immutable_read_key(repository, observed_head, "README.md")
    if (not isinstance(task_id, str) or not task_id.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in task_id)):
        raise ValueError("Invalid task identity")
    if any(type(x) is not bool for x in
           (scope_authorized, write_authorized, pending_write)):
        raise ValueError("Expected explicit authorization and write observations")
    if finding not in ("UNKNOWN", "PRESENT", "RESOLVED"):
        raise ValueError("Invalid finding status")
    for value in (finding_evidence, test_plan_evidence):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError("Expected nonempty observed evidence")
    if (finding == "UNKNOWN") != (finding_evidence is None):
        raise ValueError("Finding and evidence must be paired")
    if test_plan_evidence is not None and finding != "PRESENT":
        raise ValueError("Regression plan requires a confirmed outstanding finding")

    def paths(values):
        if not isinstance(values, (tuple, list)):
            raise ValueError("Expected explicit ordered path inventory")
        for path in values:
            immutable_read_key(repository, target_sha, path)
        if len(set(values)) != len(values):
            raise ValueError("Duplicate paths")
        return tuple(sorted(values))

    sources, tests = paths(source_paths), paths(test_paths)
    read_scope = paths(allowed_read_paths) if allowed_read_paths is not None else None
    write_scope = paths(allowed_write_paths) if allowed_write_paths is not None else None
    changed = paths(planned_changed_paths)

    def within(path, scope):
        return any(path == root or path.startswith(root + "/") for root in scope)

    # None preserves the legacy advisory caller contract. Explicitly empty
    # scope grants nothing; the strict host workflow must supply both scopes.
    outside_read = read_scope is not None and (
        not read_scope or any(not within(path, read_scope)
                              for path in sources + tests))
    outside_write = write_scope is not None and any(
        not within(path, write_scope) for path in changed)

    if set(sources) & set(tests):
        raise ValueError("Source and test roles must be distinct")
    if not isinstance(read_receipts, (tuple, list)):
        raise ValueError("Expected explicit file-read receipts")
    seen, stale = set(), False
    for receipt in read_receipts:
        if not isinstance(receipt, dict) or set(receipt) != {
                "repository", "commitSha", "path", "blobSha"}:
            raise ValueError("Invalid file-read receipt")
        name, commit, path = immutable_read_key(
            receipt["repository"], receipt["commitSha"], receipt["path"])
        blob = receipt["blobSha"]
        if (name != repo or path not in sources + tests or path in seen
                or not isinstance(blob, str) or not _SHA.fullmatch(blob)):
            raise ValueError("Receipt outside task or invalid blob identity")
        seen.add(path)
        stale |= commit != target_sha

    def result(action, path=None):
        return {"taskId": task_id, "targetSha": target_sha, "nextAction": action,
                "path": path, "pendingWrite": pending_write}

    if not scope_authorized or outside_read:
        return result("BLOCKED_SCOPE")
    if pending_write:
        return result("RECONCILE_WRITE")
    if observed_head is None:
        return result("OBSERVE_HEAD")
    if observed_head != target_sha or stale:
        return result("RECONCILE_TARGET")
    if not sources:
        return result("LOCATE_SOURCE")
    missing = [p for p in sources if p not in seen]
    if missing:
        return result("READ_TARGET_SOURCE", missing[0])
    if finding == "UNKNOWN":
        return result("ASSESS_FINDING")
    if finding == "RESOLVED":
        return result("VERIFY_EXISTING_FIX")
    if not write_authorized or outside_write:
        return result("BLOCKED_WRITE_AUTHORIZATION")
    if write_scope is not None and not write_scope:
        return result("BLOCKED_WRITE_AUTHORIZATION")
    missing = [p for p in tests if p not in seen]
    if missing:
        return result("READ_REGRESSION_TEST", missing[0])
    if test_plan_evidence is None:
        return result("PLAN_REGRESSION" if tests else "LOCATE_OR_DESIGN_REGRESSION")
    if write_scope is not None and not changed:
        return result("PLAN_CHANGED_PATHS")
    return result("PREPARE_PATCH")
