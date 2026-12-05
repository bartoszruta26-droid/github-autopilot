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


CLOCK-PREFIX-V2: use an observed ISO 8601 Europe/Warsaw timestamp with offset (or TIME_UNKNOWN) in every visible message, including startup, failure, heartbeat and final output, at all verbosity/debug levels. Header: 🤖 [AP] [timestamp] [STATUS]; explicit ASCII mode omits only the emoji. Obtain a fresh observation where available, never invent a value or substitute a Git commit timestamp. For a delayed diagnostic, pass the emission clock as `emitted_at` to `diagnostic_message`; keep the original observation as evidence only. Without an emission observation the prefix is TIME_UNKNOWN. The default 32-minute command budget is owned by the canonical coordinator, never reset it or claim background delivery.

## CI-WAIT-RESUME-V1
CI-WAIT-RESUME-V1: po zapisie i odczycie commitu utrzymuj zadanie VERIFY, zapisz dokładny SHA/ref, wymagane workflow/jobs, run/attempt, czas ostatniej obserwacji, deadline, licznik prób i nextCheckAt. Oczekujące CI nie stanowi samodzielnego powodu zakończenia. Domyślne pauzy 15/30/60 s, do 12 odczytów, respektuj Retry-After i wspólny budżet 32 min (180 s na nowy commit); nie resetuj deadline. Faktyczna pauza tylko przez zaobserwowany autoryzowany timer wykonawcy. Bez timera wykonaj niezależne READY zadanie na izolowanym ref i ponownie odczytaj CI przy najbliższej uzasadnionej okazji; nie udawaj pauzy ani nie wykonuj sztucznego spinu. Przed i po odczycie sprawdź HEAD/tree oraz kompletną, stabilną obserwację workflow i jobów. CI_PASS -> weryfikacja wszystkich kryteriów -> DONE -> wybór następnego zadania w tej samej sesji bez „kontynuuj”. CI_FAIL -> rzeczywiste logi, diagnoza i do trzech uzasadnionych prób naprawy w autoryzowanym zakresie; nie osłabiaj testów. Przy wyczerpaniu czasu/prób lub braku bezpiecznej operacji zapisz PENDING_CI, dokładny następny krok i nextCheckAt jeśli znany. Wznowienie poza sesją wyłącznie przez istniejący autoryzowany dostępny wykonawca; nie twórz harmonogramu ani nie obiecuj pracy w tle. Wszystkie komunikaty zgodnie z CLOCK-PREFIX-V2. Lokalny autopilot.ci_wait.wait_for_ci jest synchronicznym modułem z wstrzykniętymi callbackami; nie jest nowym transportem MCP, integracją runnera ani dowodem działania hosta.

A generated heartbeat or time marker is a proposal, not a receipt. Preserve `lastConfirmedMarkerAt` until the host independently confirms delivery of that marker. For compatibility `lastMarkerAt` can carry the newly proposed timestamp; do not persist it as confirmed merely because it was returned. If transport acceptance or delivery is uncertain, reconcile against that host before resending, and never retry an accepted or uncertain send solely because it is not visible yet.
