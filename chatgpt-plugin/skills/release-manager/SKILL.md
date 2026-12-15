---
name: release-manager
description: Prepare and verify versioned AutoPilot releases using exact source and CI evidence, explicit operation-specific authorization, and independent package and publication readback.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Release management — AP-087

The github-batch-operator owns the queue and authorization. Follow the canonical release-gates and GitHub Releases procedures. Preparing, merging, private updating and public distribution are separate operations.

1. 🤖 Pin repository, candidate and base SHA, reviewed diff, version and required workflow/run/attempt/job evidence. Check protection and unresolved review issues; pending, stale or missing gates are not PASS.
2. Preserve package identity, compatible manifests, default prompts, existing file inventory, licenses and intended audience. Stable releases require actual host gates; never rename a prerelease to bypass them.
3. For explicitly authorized merge, refresh PR and base/head observations, require non-draft mergeable state and expected head; never bypass protection. Independently read the resulting commit and compare its tree with the tested tree; retest a changed tree.
4. Verify artifact provenance, outer digest, inner archive integrity, path safety, member digests and complete source correspondence. Reject truncated inventory, missing bytes or unknown source.
5. Publish only with applicable explicit authorization and observed current release ID or tag state. Use conditional update where supported; reconcile unknown outcomes before retry. Private Plugin Creator and public GitHub releases have separate visibility and consent.
6. Independently read version, audience, files, release identity and relevant contents after update. Distinguish prepared, merged, published and readback-verified; leave host acceptance open until observed.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: stale CI, changed base, draft PR, duplicate release, unsafe archive path, mismatched digest, absent publication consent and unknown write outcome.
