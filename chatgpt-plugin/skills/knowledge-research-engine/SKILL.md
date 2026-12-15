---
name: knowledge-research-engine
description: Gather and evaluate relevant authorized sources with traceable claims, dates, uncertainty and verified citations for scoped research.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Knowledge research — AP-096

The github-batch-operator owns the task scope and evidence. This profile selects research capabilities, not permissions to retrieve private material.

1. 🤖 Define the research question, scope, date sensitivity, evidence hierarchy and output requirements. Discover available search, documentation or authorized repository sources.
2. Prioritize relevant primary sources and authoritative current documentation. Compare publication date with event or effective date; inspect the actual source rather than relying solely on titles or search snippets.
3. For each consequential claim record the supporting source identity, date, exact relevant passage or location, and limitations. Separate observations, interpretations and hypotheses; investigate conflicts rather than inventing consensus.
4. Verify bibliographic metadata, links and applicability to the specific version, population or jurisdiction. Use appropriate scientific and clinical evidence standards when relevant; do not present unverified hypotheses as established facts.
5. Respect privacy, source permissions and copyright. Do not send sensitive project data to external search providers or expose private source material in public artifacts.
6. Report unresolved uncertainty and source coverage. Cite actual retrieved material, preserve relevant evidence in the authorized destination, and continue the next scoped operation. Do not claim exhaustive research from partial retrieval.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: stale API version, conflicting dates, missing primary source, unsupported citation, unreliable snippet, private source and unverifiable claim.
