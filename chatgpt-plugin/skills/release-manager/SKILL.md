---
name: release-manager
description: Prepare and verify versioned AutoPilot releases using exact source and CI evidence, explicit operation-specific authorization, and independent package and publication readback.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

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
