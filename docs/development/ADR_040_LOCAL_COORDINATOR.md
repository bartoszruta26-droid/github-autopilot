# ADR-040-01 — Local coordinator reference and remote trust boundary

Status: PARTIAL / local prototype, not production distributed coordination.
Scope: AP-028, AP-030–032 (C40-03–08), based on released 0.39.9-9.
AP-025 real-host acceptance is still blocked; this prototype does not mark its dependencies DONE.

## Decision
Use a separate, owner-only SQLite database on a trusted local filesystem to test
durable registry, transactional claims and conservative branch-level exclusion.
Use one canonical logical task identity and one explicit worker binding. Hash
opaque session/worker identifiers; do not put credentials or raw host receipts in
logs. Caller authentication and authorization are mandatory and external to this
reference. SQLite BEGIN IMMEDIATE serializes cooperating local writers; no remote
adapter or background worker is provided.

## Alternatives and limits
- GitHub CAS protects a single authorized ref, not a transaction over sessions,
  tasks, PRs and releases. Keep fresh HEAD and guarded update_ref independently.
- PostgreSQL with an authenticated service/API could provide shared transactional
  state, server time and leases; select only after actual infrastructure and
  permission review. No service is provisioned here.
- MCP or a supported app transport may expose scoped capabilities, not implicit
  authority. Host session discovery, real delegation and fencing at the mutation
  target must be proved separately. No supported host-wide registry is assumed.

## Threats and exclusions
Stale writers, duplicate claims, lost responses and cross-project data exposure
must fail closed. A trusted private directory and cooperating local processes are
assumptions, not a defense against a malicious local administrator. The new
database does not coordinate with the existing WorkStore or other clients;
do not enable both as writers for the same scope. Initially lock whole
repository/ref, not overlapping file, PR or release namespaces. Expiry alone
must never authorize replay of uncertain external effects.

## Gates
GO for isolated local regression tests; PARTIAL for source implementation;
NO-GO for remote distributed execution until authenticated transport, shared
durable state, server-time leases, target-enforced fencing, recovery and real
multi-session tests are observed. No merge, installation or schedule changes are
implied by this ADR.

## Implemented local lifecycle
Session registration is idempotent and binds one logical session to one worker digest. Tasks use unique operation digests, immutable dependency lists restricted to the same repository/ref, and pinned source HEAD. A transaction claims the task and conservatively reserves the entire branch. CLAIMED can report a result to VERIFY or enter QUARANTINED. DONE requires independently supplied exact commit, current HEAD, diff/content checks and aggregate required CI; receipt identity is retained as a digest. Absence recovery requires a different worker, authenticated evidence of all effects absent and the original HEAD; attempt counters survive restart and the third absence becomes BLOCKED. No automatic replan, lease expiration, target fencing, cross-store exclusion or remote authentication exists. Dependency tasks pinned to a now-stale HEAD need a separately designed replan protocol; register subsequent work on the fresh observed HEAD. Distinct local worker labels are not proof of distinct real people or hosts.

## Local leases, fencing and recovery (AP-033–034 prototype)
Claims now issue a durable per-branch monotonically increasing generation and a local clock deadline (default 300 seconds, range 1–3600). A heartbeat uses exact owner/revision/generation and never exceeds one hour from claim issue. Successful clock observations persist a high-water mark; rollback is rejected. Explicit inspection or an expired owner heartbeat/result check quarantines the task without releasing the branch. Legacy active claims without lease data require independent reconciliation. The local owner result requires a current generation and live lease; an expired worker cannot submit directly, but a separate verifier can adopt an authoritative late effect into VERIFY after confirming the old executor has stopped. Absence recovery now requires explicit observed executor cessation as well as absence; third attempt remains BLOCKED. Existing prototype callers must supply generation to submit_result and executor_stopped to reconcile_absence. check_fence is a local observation only; it is NOT target-enforced fencing and cannot close a remote check-to-write race. The trusted local clock can be injected for tests; it is not distributed server time. No automatic reaper, remote service or new host permissions are added.

## Conflict, event and scheduling reference (AP-035, AP-049, AP-057–059 partial)
Replan is limited to unclaimed READY tasks on an unoccupied branch, with a matching revision/old HEAD and a separately authenticated diff review; identity, dependencies and attempts persist. The new HEAD becomes part of the task record, and re-registration with the old HEAD conflicts; use the existing task key. The scoped wait graph detects strongly connected cyclic components but does not choose a victim or cancel a claim. The conservative whole-branch scheme prevents multiple live claims on a branch; it is not a distributed deadlock resolver.

SQLite triggers retain revision events atomically; migration records a BASELINE for previously untracked tasks, never invents history. Cursor pages and continuity audit concern the retained local history only, not a signed append-only external log. The scheduler provides advisory priority/FIFO choice, dependency/HEAD gates, optional caller-observed start limits and time-fit estimates. It does not enforce global quota or reserve a task: repeat admission and invoke guarded claim with fresh observations. Scoped dashboard counts distinguish reservations from independently recorded results, and do not claim host concurrency or actual billing. No automatic dispatch, service or host integration.

## Store and completion integrity follow-up
The dedicated database is checked for directory privacy, regular-file identity and the coordinator schema marker on open and transaction boundaries. The lease migration marker prevents silently recreating a missing clock or fencing table; persisted lease intervals and retained generation history are checked. These are cooperative local checks, not protection against a malicious administrator or an atomic remote fencing service. Completion now requires an explicit independent executor-stopped observation, the correct owner scope, a new result SHA and previously unconsumed evidence. The prototype verify_result API requires executor_stopped. Recovery receipt reuse and duplicate completion credit within a branch are rejected. Event migration runs once; missing retained history is not fabricated after restart.

## Local admission and fair scheduling (AP-057–059 partial)
An explicitly opened branch-local window persists its immutable duration, start limit and reserve. Once configured, claims must supply the latest window key and bounded estimate; a successful atomic claim charges one start (including retries), with no refund on absence. A live window cannot be reset; replacement requires expiry and no unresolved branch claim. The reservation ledger detects counter divergence, and managed leases cannot extend past the reserve boundary. Advisory planning intersects observed caller limits with the durable window and optionally ages priorities using retained same-branch claim events, capped at 100 with FIFO ties. Dependencies require retained result and verifier evidence, not merely DONE labels. Dashboard exposes scoped budget aggregates without raw run IDs. This is a local policy, not provider quota, authenticated remote scheduling or globally enforced fencing. Legacy branches without an explicitly configured window retain the old claim contract. No automatic execution or deployment is introduced.
