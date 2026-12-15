---
name: parallel-task-manager
description: Coordinate genuinely independent authorized work when the host exposes concurrent execution and appropriate isolation, leases and verification.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Parallel task coordination — AP-092

The github-batch-operator owns the canonical queue and deadline. This profile does not create independent queues or fabricate parallel agents. Sequential execution is the default when concurrency is unavailable or unproven.

1. 🤖 Establish real executor availability, independent task dependencies, resource identities, scope, and observed budget. Shared mutable resources are not independent.
2. Before dispatch require a verified claim, ownership, revision and fencing or equivalent isolation supported by the actual transport. Never assume a local lock protects remote sessions.
3. Use separate branches or resources for independent writes; do not overwrite a candidate under test or share unprotected mutable state. Keep the same canonical task identities and retry counters.
4. Validate each result independently, including full commit SHA, changed paths and required test evidence. Reconcile unknown effects before retrying or releasing ownership.
5. Integrate changes only after dependency, conflict, authorization and exact-tree checks. Do not count duplicate results as separate completions.
6. If isolation or executor support is missing, choose one sequential task; record the reason. No background work, unsupported delegation or invented concurrency measurements.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: shared ref, stale lease, duplicate claim, expired deadline, conflicting patch, lost response, unavailable executor and safe sequential fallback.

## Local reference boundary (0.40 development)
The repository prototype LocalCoordinator uses a dedicated private SQLite database for scoped session registration, immutable task/operation keys, dependency gates and atomic whole-branch claims. It keeps CLAIMED, VERIFY and QUARANTINED exclusive; independent evidence is required for DONE or authoritative absence. The verifier must independently establish all required CI workflows; a local flag is not host authentication. Claims use bounded local leases and quarantine on expiry, not remote fencing. Never use the prototype alongside an independent WorkStore writer for the same scope or assume it is installed in ChatGPT. Keep GitHub guarded writes and independent verification; no transport means no distributed dispatch.

The 0.40 local prototype also persists per-branch generations and bounded claim leases. Use exact owner, revision and generation for renewal and local result submission. Expired claims stay quarantined; no replay until an independent verifier confirms the old executor has stopped and reconciles the actual effect. A late commit enters VERIFY, never DONE without required CI. Local check_fence cannot enforce a remote GitHub mutation; retain guarded writes and do not claim distributed fencing, automatic heartbeat or remote multi-session execution.

The local 0.40 reference additionally provides READY-only HEAD replan with retained attempts, scoped wait-graph diagnostics, transactional revision events, resumable event pages, continuity checks, advisory priority/FIFO and time-fit admission, and scoped aggregate counts. No diagnostic cancels an active claim. An event BASELINE describes only known retained state. Budget observations do not constitute provider quota enforcement; recheck current admission and claim atomically before an authorized effect. Local dashboard counts are not measurements of actual ChatGPT sessions.

The local reference can persist an explicitly authorized branch admission window, atomically charge claims, bound lease renewal by its reserve, and expose scoped budget counts. The planner intersects caller observations with that window and optionally ages priority from retained scoped claim events. These local policies do not enforce ChatGPT limits or coordinate independent hosts. Never infer provider capacity from local counters.

## Interactive stability override
Follow INTERACTIVE-LIVENESS-V1 in the canonical host execution contract. Default to one external call in flight in interactive Chat. Enable concurrency only with observed independent result delivery, isolation and status emission. On ambiguous transport or interrupted execution, reconcile the outstanding effect before sequential fallback; never replay an uncertain write. Report each wait intent, actual wait observation and result independently.


## Evidence-consistent diagnostics (AP-035/059)
The local wait graph and verifiedResults count use the same retained evidence and independent verifier predicate as claim admission. A malformed or absent receipt, wrong scope, same-worker verifier or bare DONE label must not unlock dependent work or receive verified credit. The raw states count still reflects stored labels, not acceptance. Diagnostics are scoped, advisory, local-only and do not authenticate host evidence or resolve remote conflicts automatically. The interactive stability override and canonical single queue remain mandatory.

## Explicit two-lane serial batches (0.43.3-6.15)
When the user requests two parallel works with ten sequential tasks each, interpret this as two separately scoped lanes with up to ten distinct substantive task identities per lane, not twenty commits or administrative steps. Retain the canonical queue, explicit dependency edges, observed deadline and retry history. Do not silently change the default profile for other requests.
Admit each lane only after observing an available authorized executor, isolated write scope and independent result delivery. Within a lane, the next dependent task starts only after its predecessor is independently verified. An unavailable Superpowers, Replit or other executor is not a running lane. Use the actual available sequential fallback, or independently verifiable disjoint connector operations when supported; never claim an autonomous agent was dispatched without a real receipt. Report planned tasks, verified tasks, attempts, pending CI, observed interval coverage and summed task durations separately. A test of two local lanes with ten synthetic tasks each is regression evidence, not proof of live host concurrency.

## Explicit three-lane serial batches
For an explicit 3 × 10 request, plan three isolated lanes of up to ten distinct substantive tasks each under the same canonical queue and deadline. This extends the explicit two-lane profile, without replacing it or changing default execution. A lane has at most one unresolved claim. Only a verified predecessor permits the next dependent task. Observe actual executor availability and authorization for each scope; if fewer than three workers are confirmed, allocate only the observed slots and leave the rest queued. Superpowers methodology is not an executor receipt, and an unavailable Replit project is not a running lane. Preserve INTERACTIVE-LIVENESS-V1, guarded writes, independent evidence, retry history and deduplicated task accounting. Report 30 as a planning target, never as a completed count without 30 accepted task identities. A local three-lane regression proves only local coordination, not live host execution.

## FOUR-LANE-EXPLICIT-V1 — explicit four-lane serial batches
For a request of 4 × 10, plan four independent scoped lanes of up to ten substantive tasks each. Keep the two- and three-lane explicit profiles, one canonical queue, one deadline and original retry history; do not change defaults. Admit at most the observed authorized isolated executor slots and never infer four slots from four plugin names. Each lane permits at most one unresolved claim and advances only after independent verification. Respect INTERACTIVE-LIVENESS-V1 and preserve guarded writes, evidence and budget gates. Report forty planned identities separately from actual verified identities, attempts, commits and CI. A four-thread fixture is local evidence, not proof of live host concurrency. Unavailable executors leave their tasks queued for safe sequential execution or a later observed authorized slot.
