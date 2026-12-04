---
name: autonomous-task-loop
description: Continue a scoped authorized AutoPilot queue in one session with durable verification, recovery and budget-aware stopping.
---
# Continuous execution profile — AP-077

The canonical github-batch-operator owns the single ACTIVE task, checkpoint, deadline, authorization and evidence. Use this profile for multi-unit execution within the current session; never create a second scheduler or claim autonomous background work.

1. 🤖 Recover the authoritative queue from its authorized location. Confirm scope, revision, full HEAD, access, deadline and outstanding writes before selecting any new mutation.
2. Prioritize unresolved ACTIVE or VERIFY items and reconcile uncertain writes. Select only READY work whose dependencies are satisfied; do not duplicate completed IDs.
3. Execute one meaningful unit, save the change in its designated branch with conditional update, independently read back the commit and content, then verify required tests and evidence. A commit alone does not establish DONE.
4. Update the same checkpoint and continue with the next safe authorized unit; if CI is pending, work only on an independent resource or isolated branch. Never overwrite the candidate being tested.
5. The user target is a goal, not a hard cap, unless the user expressly specifies one. Respect the fixed observed deadline, actual host limits, user stop and required platform confirmations. Do not invent elapsed time or a reason for stopping.
6. If a necessary tool or durable store is unavailable, state the affected capability and observed result, preserve the last verified state and continue independent work if permitted.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4. Keep secrets out of telemetry and checkpoints.

Acceptance scenarios: resume after lost response without duplicate write; preserve the deadline after restart; pending CI does not authorize another write to that ref; missing dependency blocks only dependent work; COMPLETE requires all scoped criteria. Real host execution needs independent observation.
