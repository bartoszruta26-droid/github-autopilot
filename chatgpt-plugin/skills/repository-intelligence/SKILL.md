---
name: repository-intelligence
description: Map authorized repository metadata and verify actual source and dependency evidence at a pinned Git commit before choosing the next scoped operation.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

# Repository intelligence — AP-085

The github-batch-operator owns the queue, authorization and evidence. Use the existing repo-map and context-selection contracts; do not create a second index of authoritative state.

1. 🤖 Pin repository, authorized paths, full commit SHA and tree SHA separately. For a known target, read only the required files and dependencies.
2. Build metadata from observed tree entries; record path, mode, type, blob SHA and known size. A truncated recursive tree is incomplete; read needed subtrees independently and record coverage. Do not follow symlinks or submodules, infer absent paths from incomplete metadata, or read outside scope.
3. Filter credentials and generated data, then prioritize target modules, relevant tests and contracts. Name filtering is not a guarantee of confidentiality.
4. Read actual definitions, imports, calls and tests at the same commit before claiming dependencies or symbols. Distinguish metadata, textual inspection and measured parsing. Use an actual parser only if available and authorized.
5. Produce concise findings with exact source path, line or symbol, full SHA and uncertainty; choose the next concrete source operation. Refresh mutable HEAD and required blobs before any write.
6. Do not cache permissions, HEAD, CI or external state as immutable facts; keep private maps in their authorized store.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: truncated tree; wrong commit; symlink; unknown size; secret path; actual source missing; dependency changes after HEAD advances. No invented AST or complete coverage.

## AP-140/142 — three-way recovery
For an authorized historical PR, obtain complete independently verified base, candidate and current-main commit/tree inventories before classifying absence or overlap. The local advisory helper autopilot.pr_reconciliation.classify_changes compares literal leaf type/mode/SHA and returns ALREADY_INTEGRATED, UNIQUE, CONFLICT, REVIEW_DELETE, REVIEW_NONREGULAR or REVIEW_PROTECTED. UNIQUE is a review candidate only; it is not permission to overlay. Reject truncation, duplicate or inconsistent identities and directory/file conflicts. Never infer semantic equivalence, ancestry, live mergeability, or access from this classifier. Verify those independently and preserve current release gates. If no local runtime is available, use actual authorized GitHub observations and the same conservative rules; do not claim the Python helper was executed.
