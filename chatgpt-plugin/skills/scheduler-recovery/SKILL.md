---
name: scheduler-recovery
description: Recover an authorized scheduled or delegated AutoPilot task from actual run observations and durable checkpoints while respecting host capabilities.
---
# Scheduled recovery profile — AP-082

Use when an observed scheduled or delegated run starts, stalls, or resumes. The github-batch-operator owns the queue and execution budget. This skill does not create schedules, poll between sessions or activate plugins by mentioning names.

1. 🤖 Identify the actual run, scheduled target, authorized scope, current host capabilities and source of checkpoint evidence. Distinguish NATIVE, verified FALLBACK, DIRECT_GITHUB and BLOCKED.
2. Reconcile outstanding operations and previous receipts before assigning work. Absence of a commit alone does not establish that a run never started or failed.
3. Preserve operation identity, observed timestamps, deadline and retry counts; do not renew a deadline merely because the session restarted.
4. If a necessary integration is missing, perform the bounded discovery and verified fallback specified by the canonical contract. Do not claim another session was created.
5. Continue available authorized work; preserve independent task outcomes. Actual schedule mutation, additional execution or external delegation requires the respective authorized host capability and consent.
6. Report observed last progress, missed or unknown state, and the next concrete operation. Never promise background monitoring, automatic wake-up or unobserved recurrence.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: unavailable native skill, no observed run, lost checkpoint, pending write, stale lease, and exhausted retry budget. Verify real scheduled-host behavior separately.

Before a final report apply EXECUTION-GATE-V5: zero verified units is an observation, not a stop reason. Successful audit and PR reads require selection and reading of the first concrete target file when authorized work remains. Use scheduled_run_decision when available or apply the equivalent textual procedure. A missing native skill does not block independent authorized work. Do not invent a stop reason or duplicate writes.
