# Bridge wire v1 — local read-only contract

This is a protocol prototype, not an installed service, authorization mechanism or verified remote connection. The only commands are health and capabilities, both with empty arguments. A successful result identifies the response kind; it does not advertise actual hardware, invoke a browser or prove an execution. The caller must independently verify authenticated transport and state. No secrets, documents, cookies or arbitrary payloads are accepted.

- Exactly the required fields, UTF-8 JSON, maximum 4096 bytes for a single message; reject duplicate keys and unknown fields. No silent type coercion, floating timestamp, trailing JSON or extension field.
- IDs: ASCII 1–64 chars, first alphanumeric, remaining alphanumeric, underscore or hyphen.
- Time: non-negative integer milliseconds, at most 2^53−1; issuedAtMs <= observed time < expiresAtMs, TTL <= 60 seconds. Receipt completion must lie within the request interval and not in the future at verification.
- Receipt must match protocolVersion, requestId, sessionId, operationKey, target and command. Error receipt does not imply success.
- JSON Schema checks shape, not relative times, authorization, duplicate JSON keys or replay. Application validators are mandatory. Fixtures contain only fictitious identifiers and synthetic time.
- AB-03–06 security gates and AB-08/22 actual transport remain open. No default endpoint, server, background listener or permission grant.

Canonical fixture names and expectations must remain synchronized in github-autopilot; compare the exact bytes when importing.

## Local manifest (static metadata)
`bridge-v1.local-manifest.json` declares only the fixed LOCAL_MODEL profile, transport NONE and two MODEL_ONLY operations. It is not a discovery result, authorization, remote capability or proof of execution. A device, endpoint, live transport, unknown operation or additional field is rejected. `bridge-v1.manifest-fixtures.json` preserves 12 shared cases; wire decoder and application validator are both required. Active response verification uses the separate live receipt helper; historical correlation remains available for audit.

Manifest origin: Android commit `72aea6666c9d3f9fef688fd8cbcb646d2b04f71b`; both fixture and manifest must remain byte-identical.

## Local evidence classification
`autopilot/android_bridge_local_evidence.py` accepts only raw static manifest/request/receipt messages and an observed local clock. The closed result enum distinguishes invalid manifest, invalid request, absent receipt, invalid receipt, local error and local correlation. It deliberately contains no DONE or live transport state, no arbitrary payload or raw data. It does not dispatch, authenticate or grant access. AP-069/AP-089 remain HANDOFF_READY for a real connection.

## Shared local replay key vectors
`replay-v1.fixtures.json` contains 10 synthetic test vectors (six valid and four rejected). Both Kotlin and Python derive a SHA-256 digest using the same scoped ASCII domain and identifier grammar. Local standalone checks passed 10/10 vectors per language; the Python probe also rejected 15 non-string inputs. This is a deterministic local reservation identifier, not authentication, anonymization, a receipt or a transport protocol. No real device identifiers or grants are exchanged. Canonical Android copy: commit `7eebd17f63b0768756e6be86e6ab06e09fb82d5d`.

## Local reservation observations
The separate `autopilot/bridge_local_reservation.py` classifier accepts only the expected synthetic scoped digest and one of the five local SQLite reservation states. An invalid scope, mismatched digest, wrong input type or unknown state produces UNVERIFIED. LOCAL_RESERVED and LOCAL_ALREADY_SEEN never imply execution, user approval or permission to retry; an unknown outcome still requires independent readback. This is not a new wire message, receipt, dispatch mechanism or authenticated transport. Four local unittest methods cover the fixed vocabulary and rejection cases.

## Local restart and independent observations
A synthetic SQLite reservation can outlive a closed in-memory session model. Reopening the fixture must not restore a grant, cached reply, authorization or evidence of live execution. A fresh session requires its own explicit local confirmation. The digest is scoped by principal/session/operation, and is not authentication. Reservation and receipt observations remain separate: RESERVED or ALREADY_SEEN cannot replace a missing receipt, override DENIED, validate an expired request, or turn a local reply into a remote receipt. A locally correlated receipt does not verify the reservation. Neither classifier authorizes retry or dispatch. The regression matrix is in `tests/test_bridge_local_evidence_separation.py`. Production recovery, host identity, transport and independent readback remain unimplemented.

### Shared aggregate local status examples
The identical `local-status-v1.fixtures.json` contains 18 synthetic cases: six accepted aggregate states and twelve rejected observations. Android compares the six accepted examples against its native status type (it does not import a wire status). AutoPilot validates all 18 plus six invalid input types, and its result vocabulary is restricted to UNVERIFIED, LOCAL_OPEN and LOCAL_CLOSED. The local Python standalone test passed three methods. No example is a live connection, grant, receipt, dispatch instruction, or production API. Canonical Android fixture commit: `cc4770033b4cd89babd6cc9d66c60d1ae448660a`.
