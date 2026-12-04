---
name: repository-intelligence
description: Map authorized repository metadata and verify actual source and dependency evidence at a pinned Git commit before choosing the next scoped operation.
---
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
