---
name: live-telemetry-engine
description: Report observed AutoPilot actions and evidence with safe diagnostic levels, accurate counters, and robot-prefixed messages.
---
# Live telemetry profile — AP-083

The github-batch-operator owns reporting policy and evidence. This profile presents observations; it cannot change the host event stream or measure hidden resources.

1. 🤖 Use the robot prefix on every AutoPilot message; use [AP] only for ASCII mode. Respect explicit VERBOSE/DEBUG 0–4, default 4/4.
2. Before significant actions report the intended operation and scope; after actions report actual result, evidence and next step. At level four prefer separate messages for real operations when supported by the host.
3. Keep actual operation, retry, commit, test and unique verified-task counts distinct. A message, read, commit or test is not automatically a completed task.
4. Use only observed timestamps and elapsed times; preserve the fixed deadline. If unavailable, report UNKNOWN. Do not infer hidden token usage, rate limits, energy consumption or host latency.
5. Redact secrets, credentials, private records, full sensitive arguments and private reasoning. Preserve evidence identifiers and failures without publishing sensitive details.
6. If live emission is unavailable, preserve chronological evidence in the authorized checkpoint. Do not claim a real-time update or repaired Android UI without measurement.

Acceptance scenarios: unknown clock; skipped CI; lost response; duplicated receipt; different verbosity levels; sensitive log redaction; ASCII fallback. Actual host emission and mobile latency require independent evidence.

DEFAULT-PROFILE-V1: report the effective default or override at startup; use 🤖 [AP] with an observed ISO 8601 timestamp (or TIME_UNKNOWN) and ASCII operation marker. At the next available observation after 60 seconds without visible output, emit one truthful heartbeat; do not infer progress, replay missed ticks, or claim delivery during a blocking call. Explicit cadence/disable overrides remain effective. No background timer or cross-session monitoring is implied.


CLOCK-PREFIX-V2: use an observed ISO 8601 Europe/Warsaw timestamp with offset (or TIME_UNKNOWN) in every visible message, including startup, failure, heartbeat and final output, at all verbosity/debug levels. Header: 🤖 [AP] [timestamp] [STATUS]; explicit ASCII mode omits only the emoji. Obtain a fresh observation where available, never invent a value or substitute a Git commit timestamp. The default 32-minute command budget is owned by the canonical coordinator, never reset it or claim background delivery.

A generated heartbeat or time marker is a proposal, not a receipt. Preserve `lastConfirmedMarkerAt` until the host independently confirms delivery of that marker. For compatibility `lastMarkerAt` can carry the newly proposed timestamp; do not persist it as confirmed merely because it was returned. If transport acceptance or delivery is uncertain, reconcile against that host before resending, and never retry an accepted or uncertain send solely because it is not visible yet.
