---
name: adaptive-reasoning
description: Select explicit verification stages proportional to task complexity, uncertainty and risk without claiming control of internal model reasoning.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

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
