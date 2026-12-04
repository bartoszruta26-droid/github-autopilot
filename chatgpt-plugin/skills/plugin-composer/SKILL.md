---
name: plugin-composer
description: Compose compatible observed plugin capabilities into a scoped sequence with typed data handoffs and verified intermediate results.
---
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
