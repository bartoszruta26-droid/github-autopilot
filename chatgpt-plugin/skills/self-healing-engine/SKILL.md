---
name: self-healing-engine
description: Classify observed failures and recover authorized AutoPilot operations without duplicate side effects, unsafe retries or escalation of privileges.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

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
