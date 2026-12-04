# Bridge wire v1 — local read-only contract

This is a protocol prototype, not an installed service, authorization mechanism or verified remote connection. The only commands are health and capabilities, both with empty arguments. A successful result identifies the response kind; it does not advertise actual hardware, invoke a browser or prove an execution. The caller must independently verify authenticated transport and state. No secrets, documents, cookies or arbitrary payloads are accepted.

- Exactly the required fields, UTF-8 JSON, maximum 4096 bytes for a single message; reject duplicate keys and unknown fields. No silent type coercion, floating timestamp, trailing JSON or extension field.
- IDs: ASCII 1–64 chars, first alphanumeric, remaining alphanumeric, underscore or hyphen.
- Time: non-negative integer milliseconds, at most 2^53−1; issuedAtMs <= observed time < expiresAtMs, TTL <= 60 seconds. Receipt completion must lie within the request interval and not in the future at verification.
- Receipt must match protocolVersion, requestId, sessionId, operationKey, target and command. Error receipt does not imply success.
- JSON Schema checks shape, not relative times, authorization, duplicate JSON keys or replay. Application validators are mandatory. Fixtures contain only fictitious identifiers and synthetic time.
- AB-03–06 security gates and AB-08/22 actual transport remain open. No default endpoint, server, background listener or permission grant.

Canonical fixture names and expectations must remain synchronized in github-autopilot; compare the exact bytes when importing.
