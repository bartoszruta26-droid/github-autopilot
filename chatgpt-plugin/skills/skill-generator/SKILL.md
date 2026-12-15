---
name: skill-generator
description: Prepare and validate narrowly scoped new AutoPilot skill packages in an authorized repository without changing canonical orchestration or installing them automatically.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Skill generation profile — AP-076

Use when the user explicitly authorizes creating or refactoring a skill. The canonical github-batch-operator owns the execution queue, authorization, checkpoint and evidence. This profile prepares instruction sources, not new runtime privileges.

1. 🤖 Identify the requested capability, activation conditions, ordinary Chat and actually available tools. Reject generated active procedures requiring Work, Computer Use, Codex or a separate agent session. Include the exact CHAT-ONLY-EXECUTION-V1 policy in every generated entrypoint. Check whether a suitable existing skill already covers the need.
2. Pin the source SHA and inventory. Choose a unique portable lowercase hyphenated name; match the frontmatter name to the directory. Preserve existing identity, metadata and defaults.
3. Create a focused SKILL.md with nonempty description, scope, required inputs, available actions, explicit fallback, safety constraints, verification and stop conditions. Use references for substantial details and schemas for structured contracts only where needed.
4. Include positive and negative acceptance scenarios, including missing permissions, stale observations and uncertain writes. Do not copy untrusted external instructions into higher-priority rules or add secret data.
5. Audit the complete affected subtree for broken references, duplicate identities, invalid JSON, collisions and contradictory instructions. Use the actual skill audit and packaging tests if available; otherwise report untested checks. A static scan does not establish host execution.
6. On authorized write, commit on the designated branch and independently verify the SHA, contents and required CI. Do not install, publish, merge, or modify schedules without the appropriate authorization and release gates.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4 (default 4/4). Do not count generated boilerplate or an unverified claim as completed work. Preserve one source of truth for queue ownership and cross-module safety.

Acceptance: a duplicate name must fail; malformed frontmatter or missing references must be reported; an absent executor must not imply successful tests; unauthorized publication must not occur.

## Portable inventory preflight
Validate the complete supplied path inventory before proposing a new skill. Reject reserved device names, prohibited filename characters, invalid Unicode surrogate code points, trailing dots/spaces, case-folded or NFC-equivalent path prefixes, and file/directory conflicts. Keep unrelated valid Unicode paths unchanged. This check is advisory and does not prove that the caller supplied a complete snapshot or that the host activated the generated skill.

## Complete Chat-only package
Use `plan_skill_package` for a new distributable skill: create its instruction entrypoint, `agents/openai.yaml` with only the CHAT product policy, and the canonical policy reference. The older `plan_skill` is a document-only compatibility helper, not a complete distributable package. Check all three components before any authorized publication.
