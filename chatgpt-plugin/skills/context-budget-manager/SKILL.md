---
name: context-budget-manager
description: Select and compact evidence-bound context for a scoped task without losing mandatory sources, authorization or pending-operation state.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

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
