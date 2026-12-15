---
name: self-healing-engine
description: Classify observed failures and recover authorized AutoPilot operations without duplicate side effects, unsafe retries or escalation of privileges.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Failure recovery profile — AP-081

The github-batch-operator owns the task, retry counter, deadline and checkpoint. This profile advises recovery in the same session, not a separate worker.

1. 🤖 Capture the operation identity, expected revision, actual error, observed scope and last verified state. Distinguish access denial, rate limit, transient failure, conflict, failed validation and unknown outcome.
2. Before retrying a possible write, reconcile the remote state using the operationKey, commit SHA, file content, release receipt or other authoritative evidence. Never repeat an unconfirmed mutation blindly.
3. For transient failures use at most three actual attempts in total, preserve counters across resume, respect Retry-After and the fixed deadline. Do not retry denied or unsafe operations. Do not claim a delay or recovery that was not observed.
4. For conflicts refresh HEAD and dependencies; replan without force. For code regressions reproduce and isolate the cause, make an authorized minimal repair and verify the new SHA.
5. If the operation is blocked, select a verified, sufficient authorized fallback or independent task. Report BLOCKED or UNKNOWN accurately. Do not invent tool availability or start a new session.
6. Record the observed result, attempts and next action in the same authorized checkpoint, without secrets or private reasoning.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: timeout after successful write; stale writer; rate limit; rejected permissions; transient failure on third attempt; exhausted deadline; unknown result. Full host recovery requires actual observations.
