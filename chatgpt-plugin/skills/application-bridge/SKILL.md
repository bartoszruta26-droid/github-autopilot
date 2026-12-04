---
name: application-bridge
description: Route scoped application commands through an observed authorized transport with typed capabilities and independently verified receipts.
---
# Application bridge — AP-089

The github-batch-operator remains the canonical queue, scope and evidence owner. This profile does not install an application, authorize a device, or create a running gateway.

1. 🤖 Discover actual application capabilities, transport identity, protocol version, supported commands, scope and required consent. An application name or planned integration is not a connection.
2. Select an authorized action with a validated input contract, stable operationKey, explicit target, bounded payload and expected receipt. Reject unknown capabilities and ambiguous destinations.
3. Preserve sensitive information in its authorized store; do not export credentials, patient records or device secrets to public repositories. Require platform confirmation for sensitive or irreversible actions.
4. Send only through a real permitted transport. Reconcile uncertain outcomes by operationKey and receipt before retrying; never use a simulated response as execution evidence.
5. Independently read the resulting state and validate identity, scope, revision and receipt. A prepared handoff without transport is HANDOFF_READY, not DONE.
6. Continue independent authorized work if the bridge is unavailable. Do not invent device connectivity, start a background listener, or alter application permissions.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: missing transport, wrong target, denied scope, stale receipt, duplicate command, unknown outcome and independent readback. Real application connection requires observed host evidence.

## APAPP/1 — local contract candidate
Use the scoped observation and grant contract described in the development ADR. The local autopilot.application_registry.discover helper selects readiness only: exact application/instance/transport/session/revision, bounded canonical capability metadata, observed clock, expiry, explicit grant and authenticated observation. No wildcard permissions, credentials, automatic connections or commands. READY is not dispatch or DONE. Unknown or revoked authorization blocks dependent work; independently verify the live transport and result. The prototype is not automatically executed by ChatGPT.
