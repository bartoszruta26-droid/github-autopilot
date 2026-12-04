# AP-036/037 — Gateway transport compatibility, preparatory ADR

Status: HANDOFF_READY design / PARTIAL. No server operation performed. AP-029 and AP-031 still require integration approval; this is not a new running service.

Observed available connector schemas during development:
- Gateway list_servers: bounded paginated inventory; exact canonical server identifier or team selector must be explicitly selected for later calls.
- Gateway server_capabilities: exact server identifier, optional refresh, bounded wait_seconds 0..30; structured OS/init/package/privilege/runtime diagnostics; provider cache up to five minutes.
- Gateway system_health: exact server identifier, basic/extended detail, bounded wait_seconds 0..30; basic read-only health, optional collectors may be warnings.

These are observed interfaces, not proof of account access, connection, server ownership, successful response or authorization. No host inventory or private identifiers were queried or saved. Do not infer platform or authority from a connector catalog. Only a specifically authorized server may be inspected.

## Proposed first adapter

Map the approved health.read operation to basic system_health and an approved discovery operation to fresh server_capabilities. Use a typed server identifier from the caller's authorized selection, not arbitrary URL, hostname guessing, shell command or model-generated selector. Independently validate the response and job receipt from the actual transport. No privilege elevation, configuration mutation or automatic deployment.

APAPP/1 is an internal contract; do not claim a provider implements that protocol directly. A trusted adapter must correlate session, scope, commandId, operationKey, revision and actual provider receipt; preserve UNKNOWN until reconciled. A fresh health observation may establish a read-only result; it cannot prove another command changed state. The local pure validators do not authenticate the transport or supply idempotency.

Next acceptance: authorized exact server, fresh structured discovery, one bounded basic health read, independent result validation and recorded evidence; then controlled endpoint command/status/cancel/verify tests, auth rejection, revocation and idempotency. No remote write until these gates and the user's scope are established.

## Retained handoff recovery
The dependency-free APAPP contract workflow supplements, never replaces, full CI. On the baseline it reproduced five missing recovery-guard assertions (run 47416815845). The local handoff adds a separate SHA-256 digest of all retained fields, including observation interval and evidence identifiers. The stable command ID still binds the operation identity, not the changing observation clock. Integrity hashes are not signatures: protect the original in an authorized trusted store. A matching fresh handoff with observed PRESENT requires VERIFY_EXISTING; UNKNOWN or absence without confirmed executor termination remains RECONCILE. ABSENT plus independently observed stopped executor can produce only RETRY_CANDIDATE, not a reservation or dispatch. Recheck authorization, time, attempt budget and atomic claim separately before any effect. No live Gateway connection was performed.

## Local one-shot ledger (AP-036)
ApplicationLedger uses a dedicated SQLite file in an owner-only local directory with transaction and file identity checks. An operation key is unique across all targets and sessions within this store; changing the stable command identity is an explicit conflict. Reserve only a currently authorized and authenticated handoff with observed clock inside its interval. Duplicate reservations return RECONCILE or VERIFY_EXISTING, never permission to dispatch. The original full handoff remains in trusted caller storage; the database retains hashes, state and a verification digest, not raw payload or credentials. Only the exact original handoff and independent authenticated readback can transition RESERVED to VERIFIED. A lost executor or process restart does not unlock a reservation. No removal or automatic retry method; a future controlled retry protocol requires separately designed authenticated effect-absence evidence, generation fencing and budget. This is a conservative local reference, not a distributed lock or security sandbox; loss or deliberate replacement of the whole authorized store outside the life of an instance is not detectable here. No transport execution or remote server connection. Keep AP-036 PARTIAL.
