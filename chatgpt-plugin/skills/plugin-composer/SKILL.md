---
name: plugin-composer
description: Compose compatible observed plugin capabilities into a scoped sequence with typed data handoffs and verified intermediate results.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Plugin composition — AP-091

The github-batch-operator owns the single queue and authorization. Composition selects actual exposed tools; it does not install plugins or expand permissions.

1. 🤖 Map the task to necessary capabilities and required evidence. Discover actual schemas, action-specific permissions, input and output contracts, and observed limits.
2. Select a minimal sufficient chain. Validate each handoff, target identity, data classification and required consent before transmitting data between tools.
3. Prefer independent immutable reads where valid. Never assume a connector returns bytes, a writable resource, or a successful action when it returns only metadata.
4. Execute in canonical order, verify each actual result, record the operationKey and appropriate receipt. Reconcile uncertain side effects before replaying a step.
5. If a capability fails, use a verified sufficient authorized substitute or block only dependent work. Do not silently downgrade required acceptance checks.
6. Record the observed chain, unavailable tools and next concrete action. No invented tool calls, cross-scope data transfer, self-installation or new host sessions.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: incompatible schema, stale discovery, denied data transfer, partial failure, missing bytes, unknown mutation and verified fallback.
