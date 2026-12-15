---
name: queue-liveness-repair
description: Recover stalled GitHub AutoPilot queues, reconcile unfinished pull requests, avoid duplicate effects, and continue eligible work after independently verified commits.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# QUEUE-LIVENESS-REPAIR-V1 (0.43.3-6.1)

Use on requests to continue interrupted work, unblock queues, recover skipped tasks or unfinished PRs, and integrate already verified changes. The github-batch-operator remains the sole canonical queue, scope, checkpoint and evidence owner. These are host-facing instructions, not a local Python runtime or an independent scheduler. Apply them with the canonical default-profile, checkpoint, recovery, operation-guard, release-gates and time-budget references.

## Admission and recovery

1. Observe the actual target repository, branch, HEAD, task dependencies, checkpoint revision and available authorized transports. Never infer a live tool from a mention. Use direct authorized GitHub when the optional orchestrator is unavailable; do not broaden permissions. If a target is ambiguous, preserve state and avoid writes to the wrong repository.
2. Reconcile ACTIVE/VERIFY and unknown outcomes before retry. A READY task may admit transitive unresolved prerequisites outside the current repair window, but never bypass explicit blocks, scope, caps or the original deadline. Do not silently enlarge the persisted pass window. Cycles, missing prerequisites and genuine blocks receive an explicit reason.
3. Check remaining time before claiming a task and immediately before invoking the executor. If expired before claiming, retain READY and drain without counting an execution. If a durable claim exists but invocation is provably unstarted, release it only after matching checkpoint revision and operationKey, branch, HEAD and clean worktree; preserve the spent attempt and stable operation identity. If the evidence is unavailable, retain ACTIVE/UNKNOWN and reconcile. Never replay a possibly applied write. Bound admission retries to three and preserve the original deadline.
4. Checkpoint each independently verified unit using observed evidence and compare-and-swap revision. In the repository's local checkpoint model, atomic replacement plus parent-directory fsync is required; ambiguous post-rename failure must be read back and reconciled, not blindly overwritten. On hosts without that facility, report the actual supported durable mechanism, not a fabricated fsync.
5. Keep CI work isolated. Do not execute the same logical task ID for the same canonical repository while previous CI is unresolved, even if branches differ. Unrelated authorized tasks may proceed with disjoint scope, independent operation identities and checkpoint protection. A pending CI is not success; distinguish exact head CI from historical and combined-tree CI.

## Recover unfinished pull requests

6. Inventory live PR state, exact head/base SHA, changed files, mergeability, required checks and semantic overlap. Prefer recovering unique changes from historical PRs into canonical code rather than importing stale shared files. Preserve historical PRs containing unreviewed unique changes. Do not close or merge based merely on titles. Use guarded expected head SHA for authorized merges and independently read back the result. Re-evaluate the base after each merge; do not treat null mergeability as true. If combined-tree CI is absent, mark integration verification pending, not full acceptance.
7. Use risk-based review stages and the remaining time admission gate. Do not claim control over model effort. Authorization checks and mandatory evidence remain required even with limited time. Release only against the canonical release gates, with exact artifact and post-publication readback; never promote an unverified full version just because a patch was merged.

## Continue and report

8. After each confirmed commit or merge, record its SHA and verification status. Select the next actual READY item, prerequisite or VERIFY action before considering a final response. Continue within the same invocation when supported and safe; preserve requested caps and one observed absolute deadline across passes, do not manufacture work to hit a commit count. A host turn limit, exhausted budget, missing authorization or unresolved safety dependency is a truthful stop condition with a durable checkpoint when possible.
9. Emit plan and observed results separately using the existing two-line telemetry contract. DEBUG reports observed SHA, CI, checkpoint and failure evidence; VERBOSE reports intended next actions. No invented heartbeat, runtime, successful test, release, or background execution. A prepared handoff is not a completed action.

## Regression acceptance examples

- Expired before claim: READY remains, no executor invocation; TIME_DRAIN is not false ACTIVE.
- Expired after claim: release only proven unstarted unchanged claim; changed worktree retains ACTIVE for reconciliation.
- Repair item depends on prerequisite outside repair window: admit safe prerequisite without altering persisted window.
- Same repository/task awaiting CI on another ref: reject duplicate; independent other repository remains eligible.
- Rename followed by failed directory fsync: reconcile observed checkpoint revision; no blind replay.
- Historical PR contains unique code and stale shared files: recover only reviewed unique changes; preserve remaining work.
- A PR head has green CI but integrated main has no CI: report merged, combined verification pending.

## Source evidence (repository snapshot, not a claim of host execution)

Repository: https://github.com/bartoszruta26-droid/github-autopilot
Integrated snapshot: `136a2e79d08303193b751ded86b30c9de00b95ca`.
Merged PRs: #202 (AP-177), #204 (AP-173), #205 (AP-182), #207 (AP-180), #208 (AP-179), #209 (partial AP-155), #203 (AP-140/142). Individual head checks were successful; combined main CI was not observed at packaging. Remaining #201/#206 and historical unique changes require reconciliation. This profile translates the verified repair behavior into plugin instructions; the Python code is not executed by the plugin merely because this skill is installed. No claim of full AP package acceptance or host measurements.
