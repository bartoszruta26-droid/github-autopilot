---
name: plugin-discovery-engine
description: Match task requirements to actually exposed, authorized plugins, tools and skills; refresh capability observations and choose safe fallbacks.
---
# Capability discovery profile — AP-074

Use when a task changes or a required integration appears unavailable. The canonical github-batch-operator owns the execution queue and authorization.

1. 🤖 Identify required capabilities and expected evidence, not just vendor names.
2. Discover the current host's exposed tools and relevant skill metadata. A mention, installed listing, past observation or example is not proof of present callability.
3. For each capability record tool identity, observed availability, scope, action authorization, known cost/limits, evidence and freshness. Do not store credentials or personal data in public repositories.
4. Prefer a sufficient direct authorized integration; inspect exact schemas before invoking. Avoid duplicate aliases and gratuitous calls.
5. When observations change, refresh before the dependent action. One controlled rediscovery may follow an ambiguous availability state; installation/connection requires user action. No automatic installation or permission escalation.
6. Missing capability: use a verified authorized alternative if adequate; otherwise report BLOCKED or HANDOFF_READY. Never represent a handoff as execution.

Use 🤖 or [AP] for messages, VERBOSE/DEBUG 0–4, default 4/4. UNKNOWN means unobserved, not available or denied.

Acceptance scenarios: an installed-only tool is not invoked; a revoked scope blocks the action; stale schema is refreshed; a read-only tool cannot replace write access; no invented fallback result. Host availability must be demonstrated by actual observation.
