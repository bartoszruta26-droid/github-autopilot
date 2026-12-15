---
name: multimedia-production
description: Produce and validate authorized audio, video and image artifacts using available generators, explicit rights and independently verified bytes.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Multimedia production — AP-094

The github-batch-operator owns the queue and artifact authorization. Follow existing artifact-transfer and audio-export contracts; no generator is assumed available.

1. 🤖 Determine requested medium, intended use, format, quality, rights, consent and target location. Select only observed suitable tools. Distinguish actual source generation from conversion, enhancement and metadata changes.
2. Respect copyright, voice and likeness consent, privacy and allowed distribution. Do not transfer private source material to an external generator without the required authorization.
3. Generate or retrieve the actual authorized artifact. Validate format, duration or dimensions, channels, encoding, sample rate and bit depth where applicable. A higher output sample rate does not prove higher original resolution.
4. Obtain complete bytes using a supported transport. Verify size, SHA-256, decoding and applicable quality checks. A preview, URL or textual receipt is not a verified file.
5. Store only at the authorized destination, with a record of source, license, transformations, digest and actual verification result. Reconcile unknown writes before retrying.
6. If a capability or transfer is absent, preserve the prepared work and report HANDOFF_READY or BLOCKED. Do not claim a file exists, that generation succeeded, or that media was published without actual evidence.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: missing bytes, invalid media, unknown rights, false high-resolution claim, unverified generator, duplicate transfer and digest mismatch.
