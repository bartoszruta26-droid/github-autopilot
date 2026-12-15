---
name: repository-intelligence
description: Map authorized repository metadata and verify actual source and dependency evidence at a pinned Git commit before choosing the next scoped operation.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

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
