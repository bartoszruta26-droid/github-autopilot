---
name: multimedia-production
description: Produce and validate authorized audio, video and image artifacts using available generators, explicit rights and independently verified bytes.
---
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
