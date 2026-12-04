---
name: context-budget-manager
description: Select and compact evidence-bound context for a scoped task without losing mandatory sources, authorization or pending-operation state.
---
# Context selection profile — AP-079

Use when the task has many files, long history, or a tight observable resource budget. The github-batch-operator remains the canonical queue and evidence owner. This profile cannot change host token limits or internal model settings.

1. 🤖 Pin scope and source SHA. Determine mandatory files, contracts, tests, current checkpoint and evidence independently of available metadata.
2. Reserve required sources first. Verify their identity, type, scope and size. Missing, stale, oversized or inaccessible mandatory evidence blocks the dependent action or requires a narrower plan.
3. Rank optional sources deterministically by priority, ascending known size and stable path. Never treat unknown size as zero. Distinguish bytes from tokens and inferred from observed metrics.
4. Compact verified facts, decisions, acceptance criteria, risk and open issues. Retain full SHA, exact paths, operationKey, revision, retry counts, deadline, user authorization, unresolved writes, and references to original proof.
5. Do not compress away evidence required for review or tests. Recheck after changes in HEAD, scope, access or source identity.
6. Report excluded sources, limits, and unresolved dependencies. Do not disclose private summaries outside the authorized scope.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: mandatory source omitted from inventory; optional source with unknown size; changed HEAD; cross-scope source; compression of pending write; misleading claim of token savings. Full acceptance requires observed host behavior.
