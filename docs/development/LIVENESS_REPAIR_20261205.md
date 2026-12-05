# LIVENESS-REPAIR-20261205

Owner request: reduce long stalls and premature termination; preserve existing safety, evidence and release gates. Baseline da893436893cba1077868fa944b475a77c54bb92. The observed main and canonical queue had 168 packages. Fifteen additional packages are planned, not implemented. Historical tasks retain their IDs and criteria. No change to installed version.

| Target | Scope | Packages | Count |
|---|---|---|---:|
| 0.43.3-4 | Minimalny start i kontekst | AP-169, AP-170, AP-171, AP-172 | 4 |
| 0.43.3-5 | Odporność na blokady | AP-173, AP-174, AP-175, AP-176 | 4 |
| 0.43.3-6 | Ciągłość wykonania | AP-177, AP-178, AP-179, AP-180 | 4 |
| 0.43.3-7 | Niezależny wykonawca i pomiary | AP-181, AP-182, AP-183 | 3 |

## 0.43.3-4

- **AP-169 FAST-BOOT (P0)** — Minimalny bootstrap: jedna obserwacja HEAD, wybór READY i pierwszy rzeczywisty krok; test porównawczy liczby wywołań i czasu, bez pomijania zgód. Dependencies: none within this plan. Existing scope: AP-133/AP-135.
- **AP-170 SMART-CACHE (P1)** — Cache tylko niezmiennych blobów według repo/SHA/ścieżki; nie buforować uprawnień, HEAD ani CI jako świeżego dowodu; test izolacji i unieważnienia. Dependencies: AP-169. Existing scope: AP-100/AP-101.
- **AP-171 LAZY-LOADING (P1)** — Ładować wyłącznie profile potrzebne do konkretnej operacji; test minimalnej ścieżki i fallbacku. Dependencies: AP-169. Existing scope: AP-074/AP-103.
- **AP-172 CONTEXT-COMPACTOR (P1)** — Kompaktować raport i kontekst bez utraty scope, deadline, operationKey, SHA, prób i kryteriów; test wznowienia. Dependencies: AP-169. Existing scope: AP-079/AP-104.

## 0.43.3-5

- **AP-173 ANTI-STALL (P0)** — Kooperacyjne obserwacje 10/20/30/60/120/180 s; oddzielić brak postępu od nieznanego skutku; niezależny zegar wyłącznie u rzeczywistego wykonawcy; test sztucznego zegara i restartu. Dependencies: none within this plan. Existing scope: AP-007/AP-023.
- **AP-174 DIRECT-FALLBACK (P0)** — Po potwierdzeniu dostępności i zgód wykonać bezpośrednio GitHub; uzgodnić nieznany zapis przed powtórką, zachować zakres i deadline. Dependencies: AP-173. Existing scope: AP-004.
- **AP-175 CIRCUIT-BREAKER (P1)** — Izolować niedostępny transport, ograniczyć próby do 3, respektować Retry-After; half-open tylko przez bezpieczny odczyt; test stanów i izolacji. Dependencies: AP-173. Existing scope: AP-007/AP-081.
- **AP-176 LIVE-STREAM (P1)** — Dwie linie, VERBOSE plan/DEBUG dowody; cel aktualizacji 20 s przy dostępnym sterowaniu, WAIT co 60 s rzeczywistej obserwacji; bez fikcyjnych heartbeat. Dependencies: AP-173. Existing scope: AP-135.

## 0.43.3-6

- **AP-177 FINAL-GATE (P0)** — Przed finalem rozstrzygnąć READY/VERIFY/blocked, budżet i nextAction; test odczyt bez zapisu, pending CI i częściowe ukończenie. Hostowa ewaluacja osobno. Dependencies: none within this plan. Existing scope: AP-133/AP-137.
- **AP-178 MICRO-BATCH (P1)** — Małe jednostki: jeden cel, atomowy zapis, niezależny odczyt, checkpoint; nie zaniżać wymaganych testów; test restartu między krokami. Dependencies: AP-177. Existing scope: AP-005/AP-134.
- **AP-179 ADAPTIVE-REASONING (P1)** — Dobierać jawne etapy kontroli do ryzyka, bez deklaracji sterowania ukrytym rozumowaniem; test niskiego i wysokiego ryzyka. Dependencies: AP-177. Existing scope: AP-080.
- **AP-180 AUTO-RECOVERY (P1)** — Odtwarzać kolejkę, deadline, próbę i nieznany skutek z CAS checkpointu; test utraty procesu i wyścigu. Dependencies: AP-177, AP-178. Existing scope: AP-134/AP-081.

## 0.43.3-7

- **AP-181 ASYNC-WORKER (P0)** — Niezależny autoryzowany runner z trwałym rejestrem, limitem czasu, izolacją i readback; test utraty UI; nie deklarować aktywacji bez rzeczywistego transportu. Dependencies: AP-180. Existing scope: AP-159/AP-160.
- **AP-182 NONBLOCKING-CI (P1)** — Przy pending CI wybrać niezależne READY na izolowanym ref; zachować dokładny SHA, limit odczytów i checkpoint; test CI pending/fail/pass. Dependencies: AP-178, AP-180. Existing scope: AP-136/AP-137.
- **AP-183 PERFORMANCE-PROFILER (P1)** — Pomiary monotoniczne per operacja/transport, p50/p95, próby, czas pierwszego komunikatu, rzeczywiste commity; porównanie przed/po i jawny brak dowodów hosta. Dependencies: AP-169, AP-173, AP-177. Existing scope: AP-097/AP-161.

## Execution and acceptance

Repair first; then four target versions per pass, up to 12 works per version, 12 tasks per work, up to 8 commits per task (later passes up to 12 where requested). These are planning targets, not a reason to manufacture tasks or commits. Shared 32-minute deadline, 180 s per new commit, original checkpoint and three real retries; preserve CI 40 observations and 35 min within original deadline. Use independent isolated work while CI is pending. Never reset time or repeat a confirmed write. A report alone is not progress. Use actual timestamps or TIME_UNKNOWN. Proposed latency targets: first visible message <=5 s, updates <=20 s when control is available, real wait observations every 60 s, zero unexplained early exits and duplicate confirmed writes. Measure host latency separately from local code. A blocked synchronous connector cannot be interrupted by a skill; do not promise timer, cancellation or background work without a real authorized executor. Explicitly record unknown outcome, reconcile before retry, and keep remaining work open. Test Android/browser/new conversation/one integration vs multiple with actual observations; no fabricated measurements. No permission expansion or publication by this plan.

## Candidate evidence (not final acceptance)

- AP-173: 6995faf3e289800ddb42c4f32ee05f54f11c2150, cooperative diagnostic and heartbeat; CI 47541467737 and compatibility 47541467745 passed.
- AP-170/AP-173: 71bc9514104ff925921948fe4d29c593bdd26057, verified cache-backed context loading and threshold corrections; CI 47541741098 and compatibility 47541741115 passed.
- AP-173 follow-up: distinguish elapsed time since operation start from idle time since real progress. The idle threshold is advisory; the original time budget and commit admission remain authoritative. No host latency or cancellation claims.
- Existing PR #191 includes local profile unit and checkpoint integration, not yet main runner wiring; #192 contains historical PR evidence; #193 contains CI startup diagnostics. Their previous exact-head CI is green but future merge bases must be reconciled. None is claimed merged here.

- Candidate 0.43.3-4: FAST-BOOT-V1 / LAZY-LOADING-V1, one-action startup planner and optional-integration tests (cef4561852bdea95b61f6f130aff1c7997e92fa0), synchronized skill and manifest source (81ca8d858c921bc17c5a8d9a72b17c32d2733fc8). AP-169 and AP-171 remain PARTIAL pending actual host observations and CI.

## Integrated repair evidence — 2026-12-05

- AP-172: 88a52609d7648605a19b8a96c0a7ffc7659b8c28, PR #196, exact candidate CI 47543720391 passed and tested tree integrated. Private compact view; full host integration and actual context measurement pending.
- AP-174: 7ef319b3facb0d086de9da392ebbe0dcca11fd83, PR #196, exact candidate CI 47543720391 passed and tested tree integrated. Canonical recovery decision; real transport fallback observation pending.
- AP-175: 7ef319b3facb0d086de9da392ebbe0dcca11fd83, PR #196, exact candidate CI 47543720391 passed and tested tree integrated. Scoped breaker with replay protection; real host circuit integration pending.
- AP-176: dd3198efdc5b7652259864f3010101d6d70fd389, PR #197, exact candidate CI 47544171535 passed and tested tree integrated. Local POSIX worker and stderr observations; Chat delivery timing not verified.
- AP-177: d5b12a14bcd3d9fb7a6cbff1d244e6457d70e974, PR #198, exact candidate CI 47544638786 passed and tested tree integrated. Local profile loop; actual host final gate and pending CI evaluation pending.
- AP-178: d5b12a14bcd3d9fb7a6cbff1d244e6457d70e974, PR #198, exact candidate CI 47544638786 passed and tested tree integrated. Sequential local acceptance loop; independent remote evidence and host tests pending.
- AP-180: d5b12a14bcd3d9fb7a6cbff1d244e6457d70e974, PR #198, exact candidate CI 47544638786 passed and tested tree integrated. Durable checkpoint and resume with exact criterion receipt; real transport recovery pending.
- AP-181: 404f069c7af04787fcf4d519b3c6db0119f65038, PR #197, exact candidate CI 47544171535 passed and tested tree integrated. Bounded local child process; separate durable remote worker and UI-loss host pilot pending.
- AP-133: d5b12a14bcd3d9fb7a6cbff1d244e6457d70e974, PR #198, exact candidate CI 47544638786 passed and tested tree integrated. Durable local profile execution and repeated units with explicit verifier; host integration pending.
- AP-134: d5b12a14bcd3d9fb7a6cbff1d244e6457d70e974, PR #198, exact candidate CI 47544638786 passed and tested tree integrated. CAS profile checkpoint integrated; remote resume and interruption validation pending.
- AP-139: 93c43f891e6249fbd1dd5eb5dd95a5514aef0f5e, PR #198, exact candidate CI 47544638786 passed and tested tree integrated. Startup failure classification recovered; complete CI acceptance scope pending.
- AP-140: 0462bb76354296749e12f34947edad08789e32fd, PR #198, exact candidate CI 47544638786 passed and tested tree integrated. Historical inventory recovered; remaining PRs still need fresh reconciliation.

Candidate 0.43.3-5 synchronizes recovery contract and manifests; later exact-head CI and release readback are separate requirements. No host speed improvement is inferred.

## Candidate 0.43.3-6

- AP-179: candidate e4bad873566302c4fd687df4b1a12718474b0b1c, PR #199. Risk-stage selection helper; real host enforcement and observation pending.
- AP-182: candidate ad8d80baf578518b605eb31751c12c4914b53e5f, PR #199. Isolated lane planning with exact pending SHA/tree, embargo and next check fit; actual remote orchestration pending.
- AP-183: candidate ad8d80baf578518b605eb31751c12c4914b53e5f, PR #199. Local operation profiler integrated into profile loop; real paired host latency evidence pending.
- AP-177: candidate 030a0c70852f206db5e611f91f0aa99ad69654e0, PR #199. Explicit bounded local profile loop CLI; actual Chat/Work final gate pending.
- AP-178: candidate 030a0c70852f206db5e611f91f0aa99ad69654e0, PR #199. Explicit independent local verifier with criterion receipt; remote evidence pending.
- AP-180: candidate 030a0c70852f206db5e611f91f0aa99ad69654e0, PR #199. Local resume loop and exact receipt bound to session/deadline; host restart tests pending.

These are candidate source references, not a claim of final CI or host success. Independent verification and release readback remain required.
