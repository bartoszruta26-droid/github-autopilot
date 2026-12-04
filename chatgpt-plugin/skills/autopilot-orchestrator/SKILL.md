---
name: autopilot-orchestrator
description: Route an authorized AutoPilot development session to the appropriate capabilities while preserving the original queue, scope, and verification gates.
---
# AutoPilot orchestration profile — AP-073

Use for coordination of a multi-step authorized task, not for granting permissions or starting another session. The existing github-batch-operator remains the canonical execution contract and single owner of ACTIVE, checkpoint, deadline, and evidence. This profile never owns a second queue.

1. 🤖 Report the observed host capabilities and task scope. Distinguish NATIVE, verified FALLBACK, DIRECT_GITHUB and BLOCKED.
2. Recover unresolved writes and VERIFY tasks before selecting READY work with satisfied dependencies. Preserve operationKey, revision, deadline and retry counters.
3. Select only actually available and authorized skills/tools for the next operation. If another skill is unavailable, apply the canonical instructions; do not pretend invocation occurred.
4. Perform one authorized unit, save on the appropriate branch, independently read back the result and check required CI. Mark DONE only on the canonical acceptance criteria.
5. Update the same checkpoint and continue while authorized work and actual host budget remain. No nested loops, new sessions, background execution, or inferred privileges.
6. If blocked, record observed cause, missing capability and safe alternative; continue independent work if possible.

Use the canonical robot prefix 🤖 (ASCII [AP]) and VERBOSE/DEBUG 0–4; default 4/4. Do not expose secrets or invent timestamps, counts or test results.

Acceptance scenarios: duplicate invocation must not create another ACTIVE task; a stale writer must stop and reconcile; a missing integration blocks only dependent tasks; an unknown write must be reconciled before retry. Actual host execution requires independent evidence. This is an instructional profile, not a new running service.
