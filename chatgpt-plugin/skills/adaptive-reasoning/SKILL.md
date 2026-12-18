---
name: adaptive-reasoning
description: Select explicit verification stages proportional to task complexity, uncertainty and risk without claiming control of internal model reasoning.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

# Adaptive analysis profile — AP-080

The github-batch-operator owns the authorized task queue. Select a documented review plan, not a hidden model configuration or a guarantee of reasoning quality.

1. 🤖 Classify scope, uncertainty, reversibility, risk, acceptance criteria and observable budget. Preserve any user-requested analysis depth when feasible.
2. Use one stage for low-risk well-understood work with straightforward verification; two stages for analysis and solution review; three for design, independent critique and verification; four for complex or high-risk work with an explicit threat/edge-case review.
3. Every profile includes an evidence check before claims or writes. High-risk, public-contract or multi-module changes require architectural review and suitable tests; do not reduce mandatory gates to save time.
4. If new evidence changes assumptions, revise the plan and repeat the affected check, bounded by the actual deadline and retry policy.
5. Report selected stages, concise findings, assumptions and observed verification outcomes. Do not expose private reasoning, invent internal token measurements or claim the skill can set model effort.
6. When evidence or budget is insufficient, report the limitation and the smallest safe next action. Do not silently downgrade safety or correctness.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: simple read-only task; risky migration; ambiguous requirement; failed validation requiring review; insufficient budget; explicit read-only mode. No profile grants mutation authority.
