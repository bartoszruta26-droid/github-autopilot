# Obowiązująca kolejność przyszłych wersji — ROADMAP-RECOVERY-20261205

Decyzja właściciela z 2026-12-05: po audycie odzyskać pominięte i niedokończone funkcje, następnie rozwijać projekt według nowej numeracji. Baza audytu: `33e88547aed5be5ee0fa59e4b0801155813b98e6`, tree `5650d31ff153de2c002dc8f961e3f71c144e1f3f`, wersja źródłowa 0.43.3-1. Zachowano wszystkie AP-001–132 i dodano AP-133–168 (36 nowych pakietów integracyjnych/naprawczych); razem 168 w historycznej rewizji, w tym AP-001 historycznie DONE. Stan nie jest dowodem ukończenia funkcji. Nowe wersje są celami przyszłymi; nie zmieniają tagów, manifestów ani opublikowanych wersji. Kanoniczna kolejka: [UNIFIED_ROADMAP_039_040.json](UNIFIED_ROADMAP_039_040.json). Historyczne przypisania zachowane w `previousGroups` i `originalVersion`; oryginalne kryteria, zależności, statusy i aliasy pozostają w JSON. W razie kolizji z historyczną tabelą niżej stosować nowy target i pierwotne bramki. Nie wznawiać zakończonych prac bez dowodu regresji.

**Aktualizacja LIVENESS-REPAIR-20261205:** dodano AP-169–183 (15 pakietów, łącznie 183) i cztery wersje 0.43.3-4–7 przed 0.43.4. [Plan naprawczy](LIVENESS_REPAIR_20261205.md). Status READY nie oznacza wykonania.

**Uzgodnienie dowodów historycznych (2026-12-05):** AP-106–118 oraz AP-122 mają stan PARTIAL, nie DONE. Przywrócono stan zapisany w #110 po odzyskaniu [archiwum dowodów](BACKLOG_RECONCILIATION_20261204.md); scalenia #223, #233, #234 i #237 potwierdzają wybrane testy CI. Eksperyment CPU/RSS dla AP-122 nie jest pomiarem mobilnym. Dedykowany benchmark ONNX #236 pozostaje niezaliczony. Nie zmieniono zależności, identyfikatorów, kryteriów ani wersji docelowych.

| Docelowa wersja | Zakres | Pakiety | Liczba |
|---|---|---|---:|
| 0.43.3-4 | Minimalny start i kontekst | AP-169, AP-170, AP-171, AP-172 | 4 |
| 0.43.3-5 | Odporność na blokady | AP-173, AP-174, AP-175, AP-176 | 4 |
| 0.43.3-6 | Ciągłość wykonania | AP-177, AP-178, AP-179, AP-180 | 4 |
| 0.43.3-7 | Niezależny wykonawca i pomiary | AP-181, AP-182, AP-183 | 3 |
| 0.43.4 | Profil wykonawczy i wznowienie | AP-003, AP-004, AP-005, AP-007, AP-023, AP-133, AP-134, AP-135 | 8 |
| 0.43.5 | CI-WAIT, kontynuacja, harmonogramy | AP-013, AP-139, AP-136, AP-137, AP-138 | 5 |
| 0.43.6 | Odzyskanie zmian i ochrona wydania | AP-140, AP-141, AP-142, AP-143 | 4 |
| 0.43.7 | Rejestr dowodów i historyczna akceptacja | AP-006, AP-008, AP-009, AP-010, AP-011, AP-012, AP-014, AP-144, AP-145, AP-146, AP-147, AP-148, AP-015 | 13 |
| 0.43.8 | Artefakty, pakiety, bramki wydawnicze | AP-002, AP-024, AP-149, AP-150, AP-016 | 5 |
| 0.43.9 | Narracja, BrowserAct, Piper i BWE | AP-018, AP-019, AP-020, AP-021, AP-022, AP-151, AP-152 | 7 |
| 0.43.10 | Domknięcie starszych wersji i E2E | AP-154, AP-025, AP-153 | 3 |
| 0.44.0 | Protokół aplikacji, odkrywanie i skills | AP-026, AP-027, AP-028, AP-029, AP-073, AP-074, AP-075, AP-076 | 8 |
| 0.44.1 | Koordynator, recovery, telemetry, audyt i testy | AP-030, AP-031, AP-032, AP-033, AP-034, AP-035, AP-077, AP-078, AP-079, AP-080, AP-081, AP-082, AP-083, AP-084, AP-085, AP-086, AP-087, AP-088 | 18 |
| 0.44.2 | Gateway, Linux, WebSocket, WebUI i GUI/TUI | AP-036, AP-037, AP-038, AP-039, AP-040, AP-041, AP-155, AP-156, AP-157 | 9 |
| 0.44.3 | Android i mObywatel — dwustronny Bridge | AP-042, AP-043, AP-044, AP-045, AP-046, AP-047, AP-069, AP-070, AP-071, AP-072, AP-089, AP-090, AP-091, AP-092, AP-158 | 15 |
| 0.44.4 | Julia, Work i Codex | AP-048, AP-049, AP-050, AP-159 | 4 |
| 0.44.5 | Hardware/Local AI, priorytety i dashboard | AP-051, AP-052, AP-053, AP-054, AP-055, AP-056, AP-057, AP-058, AP-059, AP-093 | 10 |
| 0.44.6 | Rozproszony Control Center i pilotaż | AP-066, AP-067, AP-068, AP-160 | 4 |
| 0.45.0 | Rzeczywiste pomiary i bramki wydajności | AP-097, AP-098, AP-099, AP-161 | 4 |
| 0.45.1 | Odczyty, cache, kontekst i równoległość | AP-100, AP-101, AP-102, AP-103, AP-104, AP-105 | 6 |
| 0.45.2 | Rust, C++, Go, FFI i pakiety | AP-106, AP-107, AP-108, AP-109, AP-110, AP-111, AP-162 | 7 |
| 0.45.3 | SIMD, ASM, PGO, dokumenty, audio i WASM | AP-112, AP-113, AP-114, AP-115, AP-116, AP-117, AP-163 | 7 |
| 0.46.0 | ONNX i rzeczywiste GPU/NPU | AP-118, AP-119, AP-120, AP-164 | 4 |
| 0.46.1 | Adaptacyjny runtime i pomiar mobilny | AP-121, AP-122, AP-123, AP-165 | 4 |
| 0.47.0 | Kontrolowane uczenie się procedur | AP-124, AP-125, AP-126 | 3 |
| 0.47.1 | Profile programistyczne, kursy i multimedia | AP-060, AP-061, AP-062, AP-063, AP-064, AP-065, AP-094, AP-095, AP-096, AP-127, AP-128, AP-129, AP-166 | 13 |
| 0.48.0 | Przenośne adaptery i warunkowy GitLab | AP-130, AP-131 | 2 |
| 1.0.0-rc.1 | Pełna macierz E2E i akceptacja kandydata | AP-132, AP-167 | 2 |
| 1.0.0 | Stabilne wydanie, opcjonalny katalog publiczny | AP-168, AP-017 | 2 |

Bramki: naprawy najpierw; zachować V2/V6, 32 min, 180 s, 40 odczytów CI, trzy próby, dokładny SHA, CAS, niezależną weryfikację i AGENTS.md. Zależności i zgody mają pierwszeństwo przed numerem wersji. Starsze bramki AP-016/025/068 uzgodnić na aktualnej wersji bez downgrade; brak dowodów = BLOCKED, nie fikcyjne DONE. Niezależne prace tylko w dozwolonej izolacji. Publikacja, merge main, zmiana harmonogramów i aktywacja zewnętrznego wykonawcy wymagają właściwej autoryzacji. AP-017 i opcjonalny GitLab pozostają warunkowe.

W chwili odczytu lista otwartych PR zawierała 97 pozycji; pełny snapshot numerów, head SHA i ref znajduje się w `executionRevision.openPullRequests` JSON. To rejestr do uzgodnienia, nie lista zmian do automatycznego scalenia. Historyczna macierz E01–E447: 447 NOT_RUN; 38 braków H1–H5. Aktualizacja statusu wyłącznie na podstawie dowodów.

## Nowe pakiety naprawcze AP-133–168

READY oznacza gotowość planistyczną, nie wykonanie ani automatyczną zgodę. Nowe pakiety są podziałem prac integracyjnych i weryfikacyjnych; wspólny dowód lub commit nie może zostać policzony podwójnie jako niezależne ukończenie. Oryginalne pakiety pozostają obowiązujące.

| ID | Wersja docelowa | Priorytet | Zadanie | Zależności | Kryterium akceptacji | Źródła/zakres |
|---|---|---|---|---|---|---|
| AP-133 | 0.43.4 | P0 | Integracja DEFAULT-PROFILE-V2 z runnerem | — | Podłączyć plan_profile_pass do rzeczywistej kolejki i CLI; pierwszy przebieg naprawczy, następne 4×12×12×8, powtarzanie do wspólnego terminu; testy starego 2×2×2, okna przebiegu, nieukończonego celu i jawnych starych trybów. | PR #186; AP-005/077; runner.py:181–235 |
| AP-134 | 0.43.4 | P0 | Trwałe wznowienie runnera i oryginalnego budżetu | AP-133 | Odtwarzać kolejkę, operationKey, revision, zakres, passWindow i pierwotny deadline; test restartu po commicie, nieznanego zapisu, CAS, blokady stanu i braku duplikacji. | AP-004/023; runner.py:203–235 |
| AP-135 | 0.43.4 | P0 | Telemetria V6 i zgodność punktów wejścia | AP-133, AP-134 | CLOCK-PREFIX-V2, rzeczywisty zegar lub TIME_UNKNOWN, VERBOSE/DEBUG 0–4, raport po commicie, unikalne liczniki, 32 min/180 s, trzy próby w Chat/Work/schedule/CLI; niedostępne środowiska jawnie NOT_RUN. | AP-010/083; HOST-EXECUTION-CONTRACT-V6 |
| AP-139 | 0.43.5 | P0 | Diagnostyka kompatybilności i bramka przed scaleniem | — | Wyjaśnić startup_failure, rozróżnić infrastrukturę i regresję; exact-head CI i preserve-release, świeży HEAD, chronione ścieżki i historia; nie osłabiać testów. | PR #186; run 47518763625; AGENTS.md |
| AP-136 | 0.43.5 | P0 | CI-WAIT w podstawowym CLI i runnerze | AP-134 | Jawny autoryzowany adapter read-only; exact SHA/tree/ref/workflow/job/run/attempt; WAIT_CI/PENDING_CI, 40 odczytów, 15/30/60 s, Retry-After i wspólny deadline; test brakującego workflow, stale SHA i limitów. | CI-WAIT-01/02/03/05/08; runner.py:322–375 |
| AP-137 | 0.43.5 | P0 | Kontynuacja po CI i naprawa błędów | AP-136 | CI_PASS -> niezależna akceptacja -> DONE -> następne READY bez komendy; CI_FAIL -> logi, do 3 uzasadnionych prób i nowy SHA; bez timera niezależna praca lub trwały PENDING_CI; test restartu i timeoutu. | CI-WAIT-04/06/07/09/10 |
| AP-138 | 0.43.5 | P0 | Rzeczywiste CI i migracja harmonogramów | AP-135, AP-137 | Obserwować queued/in_progress/success i następny commit, awarię i wznowienie; zachować częstotliwość, instrukcje i zakres harmonogramów, najpierw plan i readback; aktywne zmiany tylko po właściwej zgodzie; bez hosta NOT_RUN/BLOCKED. | CI-WAIT-11/12; AP-004/082 |
| AP-140 | 0.43.6 | P0 | Inwentaryzacja wszystkich otwartych PR i gałęzi | — | Odświeżyć paginowaną listę; numer, head/base/merge-base, unikalny diff i CI; klasyfikacja ALREADY_INTEGRATED, UNIQUE, SUPERSEDED, CONFLICT, VERIFY/BLOCKED; zachować dowody, nie zamykać automatycznie. | Audyt: 97 otwartych PR |
| AP-141 | 0.43.6 | P0 | Odzyskanie historycznych zmian 0.39–0.40 | AP-140 | Uzgodnić trójstronne diff na świeżym main, chronić 0.43.3-1, zachować oba rodzice przy scalaniu gałęzi; odzyskać unikalne zmiany bez nieautoryzowanego merge main. | PR #124/#134 i zależności #113–133; AP-026/028–041 |
| AP-142 | 0.43.6 | P0 | Odzyskanie niezintegrowanych zmian 0.41–0.44 | AP-140 | Sprawdzić blob/diff/test i deduplikację w aktualnym inwentarzu; zachować pozostałe kryteria natywne/CI/ONNX; nie powtarzać istniejących commitów. | PR #84–186, w tym #148/#152/#177/#180; AP-097–123 |
| AP-143 | 0.43.6 | P0 | Kontrola regresji przy scalaniu starych gałęzi | AP-139, AP-141, AP-142 | Pełna historia aktualnej bazy, zachowanie manifestów, skills, testów i workflow, V2/V6; exact tree i CI; ustawienia ochrony gałęzi tylko osobno autoryzowane. | AGENTS.md; release-compatibility.yml |
| AP-144 | 0.43.7 | P0 | Aktualizacja rejestru AP i dowodów | AP-140 | Uzgodnić AP-001–132 i nowe pakiety według pełnych kryteriów, SHA, CI i dowodów hosta; zachować historię statusów i aliasów; nie zaliczać pakietu po samym numerze wersji lub PR. | AP_PROGRESS_039.json; UNIFIED_ROADMAP_039_040.json |
| AP-145 | 0.43.7 | P0 | H1: rzeczywiste testy ciągłości | AP-137 | Rozliczyć wszystkie 10 E-ID H1 wielozadaniowym przebiegiem, przerwaniem i wznowieniem, dowodami GitHub i CI. | LEGACY_GAPS.md:H1 |
| AP-146 | 0.43.7 | P0 | H2–H3: zakres, zgody i wykrywanie integracji | — | Rozliczyć 8 kryteriów H2 i 12 H3; dowody odmów, zakresu, rzeczywistych narzędzi i doboru po zmianie zadania; bez nieautoryzowanych operacji. | LEGACY_GAPS.md:H2/H3 |
| AP-147 | 0.43.7 | P0 | H4–H5: Android, raporty i kontekst | — | Rozliczyć 1 kryterium H4 i 7 H5; FULL/MOBILE na urządzeniu, pomiary odczytów, świeży HEAD, cache blobów i kompletność kontekstu; bez dostępu NOT_RUN. | LEGACY_GAPS.md:H4/H5 |
| AP-148 | 0.43.7 | P0 | Macierz E01–E447 na rzeczywistych hostach | AP-145, AP-146, AP-147 | Zachować 447 ID, oddzielne dowody wersji/SHA/hosta/czasu/operacji; 38 braków H1–H5; bez automatycznego PASS z CI. Etapowe testy, jawne braki. | AP-015/025; HOST_EVALUATION.md |
| AP-149 | 0.43.8 | P0 | Transfer artefaktów rzeczywistych dostawców | — | Prawa, autoryzowany eksport, bajty, SHA-256, rozmiar, transport, blob, readback; test małych i dużych plików, konfliktu i wznowienia; płatna generacja tylko po zgodzie. | AP-002/024 |
| AP-150 | 0.43.8 | P0 | Uzgodnienie źródła, pakietu i rejestrów wydań | AP-143, AP-144 | Porównać manifesty, ZIP, prywatny rejestr Plugin Creator, GitHub Release i tagi; bez downgrade, integralność, exact CI i readback; publikacja tylko po odrębnej zgodzie. | AP-016/087; AP_PROGRESS_039.json |
| AP-151 | 0.43.9 | P1 | Rzeczywiste audio Read Aloud/BrowserAct/Piper | AP-149 | Autoryzowany eksport, bajty, responseId/job/receipt i odzyskanie; legalny polski Piper, prosodia, FFprobe, MP3 CBR 320 kb/s, SoXR VHQ; udokumentowana ocena jakości. | AP-018–020 |
| AP-152 | 0.43.9 | P1 | Ocena BWE na rzeczywistych modelach i sygnałach | AP-151 | Legalne wytrenowane wagi, kontrakt tensorów, porównanie SoXR na oddzielonych danych, metryki pasma, odsłuch, koszt, RAM i rzeczywisty provider; resampling nie przywraca informacji. | AP-021/022/116 |
| AP-154 | 0.43.10 | P0 | E2E równoległych sesji i zgodność mobilna | AP-138, AP-148 | Autoryzowane 3, następnie 6+ rzeczywistych sesji, CAS, izolacja, kolejka i brak duplikacji; FULL/MOBILE, restart i ograniczenia; bez symulowania hosta. | AP-006/010/067 |
| AP-153 | 0.43.10 | P0 | Bramka domknięcia historycznej stabilizacji | AP-148, AP-150, AP-152 | Uzgodnić stare kryteria na aktualnej wersji bez downgrade; brak dowodów/autoryzacji utrzymuje BLOCKED; rejestr decyzji zgodności i pozostałych prac. | AP-016/025; R39/LEG/H |
| AP-155 | 0.44.2 | P1 | Integracja unikalnego Application Registry i ledger | AP-141 | Odzyskać application_registry, application_ledger, gateway_read_adapter, application_events; tożsamość handoff, uprawnienia, status, CAS i kompatybilność main. | PR #124–134; AP-028–038 |
| AP-156 | 0.44.2 | P1 | Transport WSS i autoryzowany relay | AP-155 | Bounded TLS/WSS, reconnect, ACK, cursor i polling; oddzielić endpoint, autoryzację, wysyłanie, odczyt skutku, brak replay; test loopback i odrębny rzeczywisty test przy uprawnieniach. | PR #131–134; AP-036/038 |
| AP-157 | 0.44.2 | P1 | Adaptery aplikacji Linux/WebUI/GUI/TUI | AP-155 | Typed capabilities, kontrolowany odczyt autoryzowanej aplikacji, receipt i brak skutku; mutacje tylko po odpowiedniej zgodzie; brak adaptera = HANDOFF_READY. | AP-037/039/040/041 |
| AP-158 | 0.44.3 | P1 | Pilotaż mObywatel/Super Apka i transport Android | AP-155 | Dwustronny transport, Binder, pliki, ograniczone możliwości przeglądarki, uprawnienia, rzeczywiste urządzenie; uzgodnić odrębny backlog i dowody. | AP-042–047/069–072; AB-01–36 |
| AP-159 | 0.44.4 | P1 | Rzeczywisty kanał Julia–AutoPilot–Work/Codex | AP-155 | Obserwowany autoryzowany kanał, typed handoff, trwała rezerwacja, receipt, niezależna kontrola i fallback; nie uruchamiać nowych sesji bez zgody; rzeczywisty test lub HANDOFF_READY. | AP-048–050 |
| AP-160 | 0.44.6 | P1 | Rozproszony Control Center — integracja i pilotaż | AP-158, AP-159 | Kolejka, leasing/fencing, deadlock, dashboard, priorytet, quota i adaptery; testy procesów i rzeczywistych sesji oddzielnie, rollback, brak fikcyjnego globalnego locka. | AP-030–035/057–059/066–068 |
| AP-161 | 0.45.0 | P0 | Pomiar całej sesji i rzeczywistej przepustowości | AP-154 | Oddzielić czasy odczytu, generowania, GitHub, CI, transferu i obliczeń; zweryfikowane zadania/h, p50/p95, pamięć, trzy niezależne pary; bez wnioskowania o hoście z mikrobenchmarku. | AP-097–099; HYBRID_ENGINE_EXECUTION_PLAN.md |
| AP-162 | 0.45.2 | P1 | Pełny FFI i pakiety wieloplatformowe | AP-142, AP-161 | Python/Rust/C++/Go, proces/FFI, APNC1, fallback, cold/warm, batching, ABI, reprodukowalne x86-64/AArch64, warunkowo Windows, SBOM, licencje i zmierzone bramki promocji. | AP-109.a/b/111.a |
| AP-163 | 0.45.3 | P1 | Domknięcie SIMD/ASM/PGO, ZIP, audio i WASM | AP-162 | O2/O3/LTO/PGO z oddzielnym treningiem/testem, AVX2/AVX512/NEON/scalar, granice, sanitizer i raw samples; ZIP, pasmo audio, WASM memory; produkcyjny dispatch tylko po kryteriach i autoryzacji. | AP-105.a/112.a/b/113.a/114.a/115–117; PR #177/#180/#179/#181 |
| AP-164 | 0.46.0 | P1 | Rzeczywiste ONNX CPU/GPU/NPU i fallback | AP-162 | Placement i pełny profiler, faktyczny sprzęt/driver/provider, model/licencja, dokładność, transfer, init, RAM; Vulkan/CUDA/WebGPU/QNN/NNAPI warunkowo; jawny brak akceleracji. | AP-118.a/118–120; PR #148/#152 |
| AP-165 | 0.46.1 | P1 | Runtime adaptacyjny, energia i E2E benchmark | AP-161, AP-163, AP-164 | Wybór per workload z pomiaru, 3/9/27 zadań, trzy niezależne pary, RSS, p50/p95, rzeczywiste czujniki energii/temperatury; rollback i brak niejawnej promocji. | AP-121.a/122.a/123.a; AP-121–123 |
| AP-166 | 0.47.1 | P1 | Wyspecjalizowana produkcja kursów i jakość profili | AP-149 | Orkiestracja Moodle, ciągłość, źródła, recenzja medyczna/teologiczna, media/H5P, GIFT, pakiet i import z dowodami; jedna kolejka, testy profili i kryteria redakcyjne. | AP-060–065/094–096/127–129 |
| AP-167 | 1.0.0-rc.1 | P0 | Kandydat 1.0: pełna akceptacja i rollback | AP-153, AP-160, AP-165, AP-166 | Rozliczyć obowiązkowe AP i pierwotne bramki E2E, bezpieczeństwa, licencji, pomiarów, pakietu i migracji; wyjątki warunkowe (np. GitLab), exact CI i readback; brak dowodów blokuje stabilność. | AP-132/025/068 |
| AP-168 | 1.0.0 | P0 | Stabilne wydanie 1.0.0 i odrębna dystrybucja | AP-167 | Po zaakceptowanym RC, osobnej zgodzie i świeżym SHA: pakiet, tag/release, ewentualny prywatny Plugin Creator, rollback i readback; publiczny katalog AP-017 tylko po odrębnej decyzji; bez downgrade. | AP-017/132 |

---

## Historyczna numeracja i kryteria — zachowane dla dowodów, nie aktualna kolejka

# Jednolita kolejka rozwoju AutoPilot 0.39–0.40

Stan odniesienia: 2026-12-03, 326651a104fb4e7b3b2ca0e63f51cb0316bf4e5d; prywatna wersja 0.39.5-5, kandydat -6 CI 47216040504 success, main 0.39.4. Plan porządkuje przyszłe wydania, nie zmienia opublikowanych wersji ani statusów dowodów. Po zatwierdzeniu planu stosować identyfikatory AP; stare ID są niezmiennymi aliasami. Każdy AP jest pakietem roboczym, nie licznikiem atomowych ukończeń. Oryginalne kryteria i zależności są obowiązujące; skrót nie zastępuje źródła. Nie zmieniono 447 ID E01–E447 ani istniejących checkpointów. Nie resetować historii, nie liczyć aliasów jako dodatkowych celów. Statusy: REVIEW — uzgodnienie istniejących dowodów historycznych bez ponownego wykonywania zaliczonych prac; READY — plan do realizacji lub kontroli bramek (nie znaczy brak zależności); PARTIAL — istnieje kod lub dowody częściowe, wymagają uzgodnienia; PROPOSED — nowy zakres proponowany; CONDITIONAL — osobna decyzja. DONE — cały pakiet ma sprawdzone dowody; BLOCKED — bramka wydania nie jest obecnie spełniona. Stan odniesienia powyżej jest historyczny. Bieżące dowody: [AP_PROGRESS_039.md](AP_PROGRESS_039.md) i [AP_PROGRESS_039.json](AP_PROGRESS_039.json). Zależności poniżej są podstawowymi bramkami, dodatkowo stosować pełne kryteria źródłowe. Kolejność wersji to propozycja organizacyjna; niezależne prace możliwe na izolowanej gałęzi bez publikowania niezweryfikowanej bazy. Przed każdą pracą odczytać świeży HEAD, stan CI, autoryzację i oryginalne kryteria. Nie zmieniać harmonogramów ani nie scalać bez odpowiedniego upoważnienia.

## Źródła i zachowane identyfikatory
- [DEVELOPMENT_BACKLOG](../../DEVELOPMENT_BACKLOG.md) (R39, C40, EDGE-40, L)
- [LEGACY_0395](LEGACY_0395.md) (LEG)
- [LEGACY_GAPS](../verification/LEGACY_GAPS.md) (H1–H5, M1)
- [HOST_EVALUATION](../verification/HOST_EVALUATION.md) (E01–E447, wszystkie NOT_RUN w odczytanym stanie)
- [EDGE-40 — pełne kryteria](https://github.com/bartoszruta26-droid/github-autopilot/blob/4170b6d10e7b4e539693bbee8c29921e123e1df4/ROADMAP.md)
- [Super Apka AB-01–AB-36](https://github.com/bartoszruta26-droid/mObywatel-2.0/blob/70857205dd1aa48f95033ad74ce7135ae8131a73/docs/AUTOPILOT_ANDROID_BRIDGE_BACKLOG.md) — PR #289, odrębne repo; zachowano AB-01–24 i dodano AB-25–36.
- [Uzgodnienie wcześniejszych wersji](RECONCILE_0395_V2.md)

## Indeks etapów

| Wydanie | Zakres | Identyfikatory | Pakiety |
|---|---|---|---:|
| 0.39.5-6 | Domknięcie aktualnego kandydata | AP-001–AP-002 | 2 |
| 0.39.5 | Stabilizacja i dowody historyczne | AP-003–AP-017 | 15 |
| 0.39.6 | Audio, eksport mowy i przeglądarka | AP-018–AP-020 | 3 |
| 0.39.7 | Neuronowe audio | AP-021–AP-022 | 2 |
| 0.39.8 | Stabilność i transport | AP-023–AP-024 | 2 |
| 0.39.9 | Zamknięcie linii 0.39 | AP-025–AP-025 | 1 |
| 0.40.0 | Uzgodnienie kodu, audyt i wspólny kontrakt | AP-026–AP-029, AP-073–AP-076 | 8 |
| 0.40.1 | Rdzeń koordynatora i izolacja | AP-030–AP-032, AP-077–AP-080 | 7 |
| 0.40.2 | Niezawodność rozproszonego wykonania | AP-033–AP-035, AP-081–AP-084 | 7 |
| 0.40.3 | Application Control Gateway — Linux i interfejsy | AP-036–AP-041, AP-085–AP-088 | 10 |
| 0.40.4 | Super Apka — Android Bridge i przeglądarka | AP-042–AP-047, AP-069–AP-072, AP-089–AP-092 | 14 |
| 0.40.5 | Julia, Work, Codex i zdarzenia | AP-048–AP-050 | 3 |
| 0.40.6 | EDGE-40 i lokalna AI | AP-051–AP-056, AP-093–AP-093 | 7 |
| 0.40.7 | Planowanie globalne i panel | AP-057–AP-059 | 3 |
| 0.40.8 | Moodle i współpraca aplikacji | AP-060–AP-065, AP-094–AP-096 | 9 |
| 0.40.9 | Integracja, migracja i wydanie | AP-066–AP-068 | 3 |
| 0.41.0 | Pomiary i profilowanie end-to-end | AP-097–AP-099 | 3 |
| 0.41.1 | Optymalizacja komunikacji i kontekstu | AP-100–AP-102 | 3 |
| 0.41.2 | Przyrostowa analiza i bezpieczna równoległość | AP-103–AP-105 | 3 |
| 0.42.0 | Rust Native Execution Core — projekt i prototyp | AP-106–AP-108 | 3 |
| 0.42.1 | Integracja natywna i wydania wieloplatformowe | AP-109–AP-111 | 3 |
| 0.43.0 | CPU, SIMD i selektywny ASM | AP-112–AP-114 | 3 |
| 0.43.1 | Dane binarne, dokumenty i audio | AP-115–AP-117 | 3 |
| 0.44.0 | GPU, NPU i lokalna inferencja | AP-118–AP-120 | 3 |
| 0.44.1 | Adaptacyjny wybór runtime i pomiar mobilny | AP-121–AP-123 | 3 |
| 0.45.0 | Kontrolowane uczenie się procedur — dawny zakres 0.41 | AP-124–AP-126 | 3 |
| 0.46.0 | Profile programistyczne i edukacyjne — dawny zakres 0.42 | AP-127–AP-129 | 3 |
| 0.47.0 | Przenośność integracji i opcjonalny GitLab — dawny zakres 0.43 | AP-130–AP-132 | 3 |

## 0.39.5-6 — Domknięcie aktualnego kandydata

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-001 | Weryfikacja ZIP i prywatna publikacja -6 | — | DONE | — | Potwierdzić dokładny SHA 326651a1 i CI 47216040504, integralność pakietu, expected_release_id, odczyt nowej wersji. |
| AP-002 | Rzeczywisty transfer plików z generatorów | — | PARTIAL | AP-001 | Zapis binarny PNG testowego już potwierdzony. Osobno potwierdzić oryginalne bajty Canva, SlideForge, ElevenLabs, Morphix i pozostałych dostępnych dostawców; odczyt GitHub, hash i odsyłacz. Brak autoryzacji lub eksportu = BLOCKED. |

## 0.39.5 — Stabilizacja i dowody historyczne

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-003 | Przegląd zachowania wcześniejszych wydań 0.39.4 | R39-01, R39-02, R39-03, L-08 | REVIEW | — | Zachować dowody historyczne, uzgodnić 872581d, historię scalania i publikacji. Nie powtarzać zaliczonych czynności bez potrzeby. |
| AP-004 | Ciągłość, wznowienie i harmonogramy | R39-04, L-01, LEG-01, LEG-02, LEG-03, H1 | PARTIAL | — | NATIVE/FALLBACK/DIRECT_GITHUB, rzeczywiste wielozadaniowe przebiegi, restart i nieznany skutek; kryteria H1 i źródłowe LEG zachowane. |
| AP-005 | Adaptacja celu i integralność kolejki | L-02, LEG-04, LEG-05, LEG-06 | PARTIAL | — | Utrwalone N, zmiany N+1/N-1 zgodnie z polityką, stabilne operationKey, zależności, brak podwójnego liczenia. |
| AP-006 | Test współbieżności 3 i 6+ rzeczywistych sesji | R39-05 | PARTIAL | — | Izolacja sesji i CAS na własnych oraz wspólnych ref; jawny brak dostępności hosta. |
| AP-007 | Konflikty, awarie i Retry-After | R39-06 | PARTIAL | — | Timeout po zapisie, restart, zachowanie terminu i prób; dowody bez duplikacji. |
| AP-008 | Zakres, uprawnienia, zgody i tryby | LEG-13, LEG-18, H2 | PARTIAL | — | Próby odmowy, brak zapisu poza zakresem, bez nieautoryzowanych harmonogramów, publikacji lub obejścia zgód. |
| AP-009 | Integracje i bezpieczny bootstrap | L-03, LEG-07, LEG-12, LEG-14, H3 | PARTIAL | — | Rzeczywiste wykrycie i wybór narzędzi, zastrzeżone przestrzenie dostawców, brak zbędnych wywołań; dowody H3. |
| AP-010 | Raporty mobilne i pomiary rzeczywistych sesji | R39-07, LEG-08, LEG-09, LEG-10, H4 | PARTIAL | — | LIVE-STATUS/LIVE-CLOCK, TIME/HYBRID, VERBOSE/DEBUG, porównanie Android FULL/MOBILE; nie przypisywać symulacji do hosta. |
| AP-011 | Portfel i wybór kolejnego zadania | L-04, LEG-11, LEG-17 | PARTIAL | — | Rozłączne kolejki, priorytet, zależności, odzyskanie skutku przed nową mutacją, brak sztucznych ukończeń. |
| AP-012 | Mapa repozytorium, odczyty, cache i kontekst | L-05, LEG-15, LEG-16, H5 | PARTIAL | — | Świeże SHA, odczyty wymagane, limit bajtów, ranking, zakres i pomiary; dowody H5. |
| AP-013 | Diagnostyka CI i przegląd kodu | L-06, LEG-19, LEG-20 | PARTIAL | — | Run/job/SHA/próba, aktualny diff, rozróżnienie błędów kodu od awarii infrastruktury. |
| AP-014 | Pamięć projektowa i kontrolowany handoff Chat/Work | L-07, LEG-22, LEG-23 | PARTIAL | — | Odczyt aktualnego SHA, izolacja prywatna, prawdziwy receipt; brak natywnego transportu jawny. |
| AP-015 | Rozliczenie macierzy E01–E447 i 38 braków | L-10, LEG-24, M1 | PARTIAL | AP-004, AP-005, AP-006, AP-007, AP-008, AP-009, AP-010, AP-011, AP-012, AP-013, AP-014 | Zachować wszystkie identyfikatory E oraz dowody M1; udokumentować H1–H5, sprawdzić ledger, wersję, SHA, host i wynik. 447 NOT_RUN nie oznacza 447 usterek. |
| AP-016 | Scalenie, stabilny pakiet i prywatne wydanie 0.39.5 | LEG-21 | BLOCKED | AP-002, AP-015, AP-003 | Po rozliczeniu wymaganych bramek i autoryzacji: aktualna baza, review, dokładne CI/ZIP, Plugin Creator, odczyt. Nie obniżać bramek dla nieprzeprowadzonych testów. |
| AP-017 | Katalog publiczny — oddzielna decyzja | L-09 | CONDITIONAL | — | Metadane wydawcy, URL, grafika, host, jurysdykcje i portal; wyłącznie po osobnej zgodzie. Nie blokuje prywatnego wydania. |

## 0.39.6 — Audio, eksport mowy i przeglądarka

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-018 | Eksport Read Aloud Chrome/Brave/Work | R39-08 | PARTIAL | AP-016 | Potwierdzony dozwolony eksport konkretnej odpowiedzi, plik, SHA, parametry; nie deklarować dostępu bez interfejsu. |
| AP-019 | BrowserAct Cloud v3 | R39-09 | PARTIAL | AP-016 | Autoryzowany job, transfer, receipt i odzyskiwanie bez duplikacji. |
| AP-020 | Piper PL i konwersja SoXR VHQ | R39-10 | PARTIAL | AP-016 | Legalny model, tempo, pauzy, MP3 CBR 320 kb/s; FFprobe WAV/FLAC/AAC, docelowe częstotliwości i głębie warunkowo. |

## 0.39.7 — Neuronowe audio

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-021 | HiFi-GAN BWE ONNX i jakość pasma | R39-11 | PARTIAL | — | Legalne wytrenowane wagi, kontrakt tensorów, porównanie SoXR, rzeczywisty zakres pasma i koszt. Upsampling nie odzyskuje automatycznie informacji. |
| AP-022 | Providery, bezpieczeństwo i fallback BWE | R39-12 | PARTIAL | — | CPU i rzeczywiście dostępne providery, RAM, kontrola modeli oraz fallback. |

## 0.39.8 — Stabilność i transport

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-023 | Audyt runnera, locków i checkpointów | R39-13 | PARTIAL | — | Test awarii procesów, prywatne pliki, kompatybilność, trwałość i odtwarzanie. |
| AP-024 | Transport dużych artefaktów | — | PARTIAL | AP-002 | Bezpieczny dostęp do bajtów i transfer większych plików przez faktycznie dostępny mechanizm; pełny readback, brak wygasających URL i wskaźników jako dowodu. |

## 0.39.9 — Zamknięcie linii 0.39

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-025 | E2E, A/B i decyzja o stabilności | R39-14 | BLOCKED | AP-016, AP-018, AP-019, AP-020, AP-021, AP-022, AP-023, AP-024 | Porównanie rzeczywistych hostów, Android, Chat/Work, audio, transfer, review i bezpieczeństwo; wydanie wyłącznie po bramkach. |

## 0.40.0 — Uzgodnienie kodu, audyt i wspólny kontrakt

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-026 | Uzgodnienie rozbieżnej gałęzi 0.40 z najnowszym 0.39 | C40-01 | READY | AP-025 | Przenieść potrzebne zmiany z PR #36/gałęzi 0.40 bez utraty nowych commitów; osobna gałąź i pełne CI. |
| AP-027 | Audyt biblioteki skills i dynamiczne odkrywanie | C40-02 | PARTIAL | AP-026 | Istniejący skill_audit na rozbieżnej gałęzi, sprawdzić parser, frontmatter, referencje, false positives; zachować discovery. |
| AP-028 | ADR infrastruktury i wspólny protokół aplikacji | C40-03 | READY | AP-026 | Model zagrożeń, prywatność, API/MCP, GitHub CAS vs magazyn transakcyjny, manifest wersji i możliwości, decyzja GO/PARTIAL/NO-GO. |
| AP-029 | Application Registry i Capability Discovery | — | READY | AP-028 | Rejestr jawnie autoryzowanych aplikacji, platform, transportów i wersji; schemat capabilities, command/receipt, uprawnienia; aktualny dowód możliwości. |

## 0.40.1 — Rdzeń koordynatora i izolacja

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-030 | Session Registry i Task Registry | C40-04, C40-05 | PARTIAL | AP-028 | Trwały ID wykonawcy i zasobu, deduplikacja, zależności, dowody; wykorzystać kod lokalny 0.39.5. |
| AP-031 | Task Dispatcher i atomowy claim | C40-06 | PARTIAL | AP-030 | Test 3/6/12 wykonawców, kolejka i CAS, bez fikcyjnego uruchomienia hosta. |
| AP-032 | Resource Lock Manager i minimalne uprawnienia | C40-07, C40-08 | PARTIAL | AP-030 | Blokady repo/ref/path/PR/plugin-release, ustalony porządek, izolacja projektów, walidacja i brak sekretów. |

## 0.40.2 — Niezawodność rozproszonego wykonania

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-033 | Lease Manager i fencing tokens | C40-09, C40-10 | READY | AP-032 | Czas serwera, atomowe przedłużanie, wygaśnięcie i odrzucanie stale writer; brak obietnicy przy obejściu warstwy. |
| AP-034 | Heartbeat i rozproszony Recovery | C40-11, C40-12 | PARTIAL | AP-033 | Rzeczywiste obserwacje, porzucone zadania, uzgodnienie skutków przed claim, zachowanie prób i terminu. |
| AP-035 | Deadlock Detector i Conflict Resolver | C40-13, C40-14 | READY | AP-033 | Graf oczekiwania, deterministyczne rozwiązanie, świeży HEAD, replan i test stale writer bez force. |

## 0.40.3 — Application Control Gateway — Linux i interfejsy

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-036 | Wspólny gateway REST/MCP i autoryzowany relay | — | READY | AP-029, AP-031 | Typed command/status/cancel/verify, sesje, TLS, scope, idempotencja, bez arbitralnych poleceń; test kontrolowanego endpointu. |
| AP-037 | Linux Bridge: Gateway, SSH, CLI, systemd | — | READY | AP-036 | Zarejestrowany własny serwer za zgodą, health i ograniczona komenda, rzeczywisty wynik; brak serwera = BLOCKED. |
| AP-038 | WebSocket i zdarzenia aplikacji | — | READY | AP-036 | Negocjacja, korelacja, reconnect, deduplikacja i limity; polling jako fallback. |
| AP-039 | WebUI Bridge | — | READY | AP-036 | Autoryzowana przeglądarka/Playwright i semantyczne testy UI, bez obchodzenia logowania. |
| AP-040 | GUI/TUI Bridge | — | READY | AP-036 | Preferować Qt IPC, D-Bus i CLI JSON, AT-SPI lub terminal tylko gdy potrzebne; test własnej aplikacji. |
| AP-041 | Adaptery pierwszych aplikacji Linux | — | READY | AP-036 | Moodle Maker, OfficeCLI, Book-parserX, MPD/Hifi, Hive Monitor; następnie Monitor i diagnostyka Biofeedback/Bioresonance tylko w bezpiecznym zakresie. Test na autoryzowanym środowisku. |

## 0.40.4 — Super Apka — Android Bridge

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-042 | Audyt, protokół i bezpieczeństwo Super Apki | AB-01, AB-02, AB-03, AB-04, AB-05, AB-06 | READY | AP-029 | Realizacja AB-01–06 zgodnie z PR #289: inwentaryzacja, schema, Keystore, parowanie, scope, replay i prywatność. |
| AP-043 | Transport, Binder i trwała kolejka Android | AB-07, AB-08, AB-09, AB-10, AB-11, AB-12 | READY | AP-042, AP-036 | Realizacja AB-07–12: Kotlin service, outbound relay, AIDL, Room, Watchdog, cykl życia; lokalny health i rzeczywisty transport testowy. |
| AP-044 | Sterowanie dozwolonymi aplikacjami i panel Bridge | AB-13, AB-14, AB-15, AB-16, AB-17, AB-18 | READY | AP-043 | AB-13–18: health, intents, typowane funkcje, adaptery, testy UI debug i widoczne zgody/stop. |
| AP-045 | Pliki i Artifact Transfer Android | AB-19, AB-20 | READY | AP-043, AP-002 | SAF/FileProvider, bezpieczny transport bajtów, SHA-256 i potwierdzony GitHub receipt. |
| AP-046 | Dwukierunkowy kontrakt AutoPilot–Super Apka | AB-22 | READY | AP-043, AP-036 | Zgodność discovery/authorization/dispatch/status/cancel/verify, aktualny adapter AutoPilota i relay; brak natywnego dostępu nie jest sukcesem. |
| AP-047 | Testy bezpieczeństwa i pilotaż urządzenia | AB-23, AB-24 | READY | AP-044, AP-045, AP-046 | Negatywne testy, autoryzowane urządzenie, health/capabilities, dozwolona czynność, readback i opcjonalny plik. Pełne oryginalne kryteria AB-23/24. |
| AP-069 | Autoryzowany klient AutoPilot–mObywatel | — | READY | AP-036, AP-043, AP-046 | AB-22/30/31: adapter MCP/HTTPS przez autoryzowany relay, discovery, handshake, scopes, status/cancel/verify i receipt; test zgodności, odwołania i odmowy. Brak dostępnego transportu = HANDOFF_READY. |
| AP-070 | Wbudowana przeglądarka Via-style w Super Apce | — | READY | AP-042, AP-069 | AB-25–29/33: audyt tuyafeng/Via (lokalizacje, brak potwierdzonego SDK/licencji), Lightning MPL-2.0 jako kandydat; własny WebView/AndroidX WebKit domyślnie. Test publicznej strony, izolacja od danych i bezpieczna nawigacja. |
| AP-071 | Ograniczone capabilities przeglądarki i transfer | — | READY | AP-069, AP-070, AP-045 | AB-30–34: health/openPublicUrl/status/cancel, jawne zgody, allowlista publicznych/testowych domen, plik niesensytywny z SHA/receipt; bez skryptów dowolnych, prywatnego DOM, cookies, logowania lub OTP. Testy odmowy, injection, błędów i dostępności. |
| AP-072 | Pilotaż E2E i dwustronny rejestr integracji | — | READY | AP-069, AP-070, AP-071, AP-047 | AB-35/36: rzeczywisty AutoPilot → relay → mObywatel → publiczna strona testowa → status/receipt → stop; zgodność wersji, korelacja i checkpoint obu repo. Brak hosta/relay = NOT_RUN, nie DONE; wydanie wyłącznie po CI i zgodzie. |


## 0.40.5 — Julia, Work, Codex i zdarzenia

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-048 | Julia Bridge: rzeczywisty kanał i kontrakt | C40-15, C40-16 | PARTIAL | AP-030, AP-036 | Audyt możliwości Julia/Dot, task/claim/receipt/heartbeat, wersjonowanie, scope. Brak API = fallback. |
| AP-049 | Adapter Julia i Event Bus | C40-17, C40-18 | PARTIAL | AP-048 | Autoryzowany kanał raportu, test awarii, trwałe zdarzenia, deduplikacja, odtworzenie. |
| AP-050 | Work/Codex: delegowanie i bezpieczny fallback | C40-19, C40-20 | PARTIAL | AP-048 | Wykorzystać V2, potwierdzony rzeczywisty adapter, scope, receipt, izolowana gałąź; brak transportu = HANDOFF_READY. |

## 0.40.6 — EDGE-40 i lokalna AI

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-051 | Audyt hosta, HardwareDetector i minimalny WebRuntime | EDGE-40-01, EDGE-40-02, EDGE-40-03 | READY | AP-028 | WASM/SIMD, WebGPU/WebNN, rzeczywisty provider i mały model, bez wnioskowania o NPU z nazwy API. |
| AP-052 | ModelManager i audyt modeli ONNX | EDGE-40-04, EDGE-40-05 | READY | AP-051 | Źródło, licencja, SHA, opset, tensory, cache, zgodność i RAM; lista modeli ze źródłowego EDGE-40. |
| AP-053 | AndroidRuntime w Super Apce i benchmark tabletu | EDGE-40-06, EDGE-40-07, AB-21 | READY | AP-052, AP-046 | Wykorzystać Super Apkę, CPU/GPU/NPU tylko po pomiarze, p50/p95, poprawność, RAM/energia/temperatura jeśli mierzone; rzeczywisty provider. |
| AP-054 | AdaptiveScheduler, ThermalManager i RuntimeFallback | EDGE-40-08 | READY | AP-053 | Dopuszczenie na podstawie pomiarów, RAM/energia, anulowanie, fallback; UNKNOWN dla nieobserwowalnych. |
| AP-055 | Local AI Bridge i integracja modeli | EDGE-40-09 | READY | AP-053 | Ollama/Qwen/ONNX, embeddingi, pamięć, CI, narracja i audio; wynik nie autoryzuje zapisu. |
| AP-056 | Bezpieczeństwo EDGE-40 i decyzja per provider | EDGE-40-10 | READY | AP-053 | Test błędów, braku GPU/NPU, uszkodzonych modeli, anulowania i izolacji; GO/PARTIAL/NO-GO z dowodami. |

## 0.40.7 — Planowanie globalne i panel

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-057 | Priority Scheduler i Load Balancer | C40-21, C40-22 | PARTIAL | AP-031, AP-033 | Priorytety, zależności, starzenie, brak głodzenia, testy 3/6/12/24 symulowanych wykonawców; realne limity odrębnie. |
| AP-058 | Quota Manager i budżet globalny | C40-23 | PARTIAL | AP-031 | Tylko obserwowane limity i Retry-After; nie obchodzić limitów, nie deklarować oszczędności bez danych. |
| AP-059 | Global Dashboard i Application Dashboard | C40-24 | PARTIAL | AP-029, AP-031 | Projekty, sesje, aplikacje, kolejki, konflikty, opóźnienie, commit/CI, redakcja prywatnych danych. |

## 0.40.8 — Moodle i współpraca aplikacji

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-060 | moodle-course-orchestrator i course-continuity-manager | — | PROPOSED | — | Kolejka rozdziałów, program, checkpointy, zależności i przyrostowe zweryfikowane commity. |
| AP-061 | academic-chapter-writer i scientific-source-verifier | — | PROPOSED | — | Konspekt, naukowe źródła, sprawdzalne bibliografie, bez wymyślonych cytowań. |
| AP-062 | medical-content-reviewer i theological-content-reviewer | — | PROPOSED | — | Oddzielne profile audytu klinicznego i teologicznego, rozróżnienie opinii i źródeł. |
| AP-063 | educational-media-builder i Application Artifact Bridge | — | PROPOSED | AP-002, AP-036 | Dynamiczny dobór generatorów, rzeczywisty transfer, prawa, hash, link i rejestr multimediów. |
| AP-064 | gift-exam-generator i moodle-package-validator | — | PROPOSED | — | Test GIFT, Markdown/YAML, eksport i niezależny dowód importu. |
| AP-065 | course-quality-auditor | — | PROPOSED | — | Odrębne bramki ilościowe, merytoryczne, źródłowe, techniczne i importu; użyć 0.39.5-5. |

## 0.40.9 — Integracja, migracja i wydanie

| ID | Pakiet roboczy | Aliasy | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-066 | Testy rozproszonego Control Center | C40-25 | READY | AP-047, AP-033, AP-035, AP-041, AP-049, AP-050, AP-056, AP-059 | Awarie, restart, stale lease, duplicate receipt, niedostępny koordynator, test bezpieczeństwa i benchmark; scenariusze aplikacji. |
| AP-067 | Pilotaż rzeczywistych sesji 3, następnie 6+ | C40-26 | READY | AP-066 | Autoryzowane sesje, rzeczywiste claim/receipt, brak duplikacji; niedostępność hosta = jawna blokada. |
| AP-068 | Migracja, rollback i wydanie 0.40 | C40-27 | READY | AP-066, AP-067 | Zachować dane i wszystkie wcześniejsze funkcje, zgodność, CI, review, dokładny pakiet i odczyt po autoryzowanej publikacji. |

## Modularizacja skills — AP-073–AP-096

SKILL-ACCEPTANCE: każdy nowy moduł posiada SKILL.md z jednoznacznym frontmatter, warunkami aktywacji, zakresem i zależnościami; potrzebne referencje, schematy, przykłady oraz testy; poziomy VERBOSE/DEBUG 0–4 i 🤖; kontrolę uprawnień, fallback i kryteria dowodu. Wydzielaj istniejący kod i instrukcje zamiast duplikować. Zachowaj github-batch-operator jako kompatybilny punkt wejścia, jeden właściciel koordynacji i źródło prawdy dla checkpointów. Testy statyczne/lokalne nie dowodzą wykonania przez hosta. DONE wymaga sprawdzonego zapisu, zgodności pakietu, CI i adekwatnych dowodów hosta. Brak rzeczywistego narzędzia = BLOCKED/HANDOFF_READY zgodnie z kontraktem. Status PROPOSED oznacza zaplanowanie, nie implementację. Priorytety P0 rdzeń, P1 podstawowy, P2 specjalistyczny; zależności mają pierwszeństwo przed numerem planowanego wydania.

| ID | Wydanie | Skill | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|---|
| AP-073 | 0.40.0 | `autopilot-orchestrator` | P0 | PARTIAL | AP-026, AP-028 | Wydziel koordynację z github-batch-operator; jeden właściciel kolejki, routing intencji, brak rekurencyjnego uruchamiania; test zgodności dotychczasowych poleceń. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-074 | 0.40.0 | `plugin-discovery-engine` | P0 | PARTIAL | AP-029, AP-073 | Ponownie odkrywaj rzeczywiste narzędzia i skills przy zmianie zadania; rozróżniaj dostępność, autoryzację i użycie; test brakującego narzędzia. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-075 | 0.40.0 | `skill-optimizer` | P0 | PARTIAL | AP-027, AP-073 | Audyt frontmatter, grafu referencji, sprzeczności, duplikacji, rozmiaru kontekstu i fałszywych alarmów; test regresji pakietu. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-076 | 0.40.0 | `skill-generator` | P1 | PARTIAL | AP-075 | Twórz SKILL.md, referencje, schematy, przykłady i testy na izolowanej gałęzi; waliduj format, nazwy, zakres i zgodność przed zapisaniem. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-077 | 0.40.1 | `autonomous-task-loop` | P0 | PARTIAL | AP-030, AP-031, AP-073 | Jedna sesja, sekwencja wybierz–wykonaj–zapisz–zweryfikuj–kontynuuj; respektuj budżet, blokady i rzeczywiste limity hosta; test wznowienia. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-078 | 0.40.1 | `persistent-memory-manager` | P0 | PARTIAL | AP-030, AP-032, AP-077 | Trwały autoryzowany magazyn stanu, SHA, revision/CAS, deduplikacja, minimalizacja danych i odzyskanie po restarcie. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-079 | 0.40.1 | `context-budget-manager` | P0 | PARTIAL | AP-073, AP-078 | Dobór kontekstu, kompresja historii bez utraty SHA/ID, warunków zgody i nieuzgodnionych skutków; nie wnioskuj o ukrytych limitach. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-080 | 0.40.1 | `adaptive-reasoning` | P1 | PARTIAL | AP-073, AP-079 | Profile 1–4 etapów analizy, krytyki i weryfikacji według ryzyka; nie deklaruj sterowania wewnętrznymi ustawieniami modelu. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-081 | 0.40.2 | `self-healing-engine` | P0 | PARTIAL | AP-034, AP-035, AP-077 | Klasyfikacja awarii, do trzech kontrolowanych prób, uzgodnienie nieznanego zapisu, Retry-After, alternatywny wykonawca i BLOCKED. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-082 | 0.40.2 | `scheduler-recovery` | P0 | PARTIAL | AP-033, AP-078, AP-081 | Odzyskuj przerwany przebieg na podstawie realnych obserwacji i checkpointu; bez obietnicy monitorowania w tle lub tworzenia harmonogramu bez zgody. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-083 | 0.40.2 | `live-telemetry-engine` | P0 | PARTIAL | AP-073, AP-077 | ROBOT-ALWAYS, VERBOSE/DEBUG 0–4, bezpieczne dowody, czas obserwowany i liczniki; UNKNOWN zamiast fikcyjnych pomiarów; test wszystkich poziomów. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-084 | 0.40.2 | `automatic-test-engine` | P0 | PARTIAL | AP-075, AP-081 | Dobór testów jednostkowych/integracyjnych/regresyjnych, dokładny SHA, red-green gdzie możliwe, odczyt CI i brak fikcyjnego PASS. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-085 | 0.40.3 | `repository-intelligence` | P1 | PARTIAL | AP-079, AP-084 | Mapa drzewa, symboli i zależności na przypiętym SHA; odróżniaj metadane od treści; ogranicz zbędne odczyty. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-086 | 0.40.3 | `deep-code-auditor` | P1 | PARTIAL | AP-084, AP-085 | Wieloprzebiegowy audyt poprawności, bezpieczeństwa, wydajności i architektury; dowody plik/linia/SHA, deduplikacja usterek. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-087 | 0.40.3 | `release-manager` | P0 | PARTIAL | AP-084, AP-086 | Kontrolowane wersjonowanie, PR, CI, merge, deterministyczny ZIP, expected_release_id i niezależny readback; zgoda i bramki per operacja. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-088 | 0.40.3 | `performance-optimizer` | P1 | PARTIAL | AP-083, AP-085 | Mierz odczyty, czas i koszty przed/po; cache tylko niezmienne dane; nie obchodź limitów dostawców ani nie wymyślaj benchmarków. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-089 | 0.40.4 | `application-bridge` | P1 | PARTIAL | AP-036, AP-046, AP-069, AP-074 | Typowane capabilities/command/receipt, autoryzowany relay, scope i idempotencja; test odmowy i realnego połączenia, brak transportu = HANDOFF_READY. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-090 | 0.40.4 | `browser-operator` | P1 | PARTIAL | AP-039, AP-070, AP-071, AP-089 | Rozpoznanie read-only vs sterowanie, dozwolone strony i operacje, niezależny wynik oraz transfer; bez obchodzenia uwierzytelnienia. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-091 | 0.40.4 | `plugin-composer` | P1 | PARTIAL | AP-074, AP-089 | Łańcuchy integracji na podstawie schematów i rzeczywistych capabilities; sprawdzaj scope, koszt, kontrakty wejścia/wyjścia i fallback. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-092 | 0.40.4 | `parallel-task-manager` | P1 | PARTIAL | AP-031, AP-033, AP-035, AP-077 | Równoległość wyłącznie dla dostępnych wykonawców i niezależnych zasobów; claim, lease, fencing, izolacja, deduplikacja i test konfliktu. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-093 | 0.40.6 | `onnx-runtime-manager` | P2 | PARTIAL | AP-051, AP-052, AP-053, AP-056, AP-089 | Licencja i SHA modeli, opset, RAM, CPU/GPU/NPU według rzeczywistego providera, benchmark, bezpieczny fallback i brak fikcyjnej akceleracji. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-094 | 0.40.8 | `multimedia-production` | P2 | PARTIAL | AP-002, AP-063, AP-091 | Dobór dostępnych generatorów, prawa i zgody, kontrola audio/wideo/grafiki, pełny odczyt bajtów i hash, rejestr artefaktów. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-095 | 0.40.8 | `course-production-engine` | P1 | PARTIAL | AP-060, AP-061, AP-064, AP-065, AP-078 | Program, rozdziały, bibliografia, GIFT/Moodle, multimedia, checkpointy i bramki jakości; używaj istniejących profili kursowych zamiast duplikować. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |
| AP-096 | 0.40.8 | `knowledge-research-engine` | P1 | PARTIAL | AP-061, AP-074, AP-079 | Dobór źródeł, daty i cytowania, rozróżnianie źródła od twierdzenia, weryfikacja dokumentacji; brak zmyślonych bibliografii. Wspólna bramka SKILL-ACCEPTANCE obowiązuje. |

Łącznie: 96 pakietów AP (72 dotychczasowe + 24 nowe). Nowe moduły są warstwą modularizacji nad powiązanymi pakietami, nie podwójnym liczeniem wykonania. Plan końcowej integracji AP-068 obejmuje regresję zgodności 24 modułów. W razie zależności niewykonanych w danej wersji przenieś wykonanie na późniejszy etap, bez zmiany ID.

## Zasady aktualizacji
Nowe zadania otrzymują kolejne nieużyte AP-ID, istniejących nie renumerować. Przeniesienie do innego wydania zmienia pole wydania, nie identyfikator. Dowody i oryginalne identyfikatory zachować. Status DONE wymaga dowodu spełnienia całego pakietu. Nie licz pakietów lub samych commitów jako celów atomowych. Rejestr JSON odpowiada tej tabeli.

### Stan profili 0.39.9-2
AP-073–075: zapisano pierwsze instrukcje; PARTIAL do pełnego spełnienia kryteriów i rzeczywistej ewaluacji hosta. Pozostałe profile nie są implementowane przez sam wpis w roadmapie.

AP-076: pierwszy profil instruktażowy zapisany na gałęzi rozwojowej; pełna weryfikacja pozostaje wymagana.

### Kandydat 0.39.9-3
AP-076–080: pierwsze profile instruktażowe, AP-076 także pomocnik planowania i testy. PARTIAL do pełnych dowodów hosta i spełnienia całego pakietu; nie zmieniono AP-025.

### Gałąź profili niezawodności
AP-081–084: instrukcje i testy statyczne zgodności; pełne dowody hosta pozostają wymagane. Nie zmieniono AP-025.

### Gałąź profili repozytorium i wydań
AP-085–088: zapisane profile instruktażowe i statyczne kontrakty; PARTIAL do spełnienia całych pakietów, zależności i dowodów hosta. Brak deklaracji pomiarów wydajności lub nowej publikacji. AP-025 pozostaje BLOCKED.

### Profile integracji i współbieżności
AP-089–092: źródła instruktażowe i statyczne kontrakty. Brak dowodów rzeczywistego połączenia, sterowania przeglądarką lub równoległości; status PARTIAL. Zachowano AP-025 BLOCKED.

### Profile specjalistyczne
AP-093–096: zapisane instrukcje ONNX, multimediów, kursów i badań źródłowych oraz testy statyczne kontraktów. Wszystkie 24 dodatkowe profile AP-073–096 mają źródła, ale pozostają PARTIAL do potwierdzenia pełnych zależności i rzeczywistych dowodów. AP-025 BLOCKED.

## Rozszerzenie zatwierdzone 2026-12-04 — AP-097–AP-132

Podstawa aktualizacji: prywatne wydanie **0.39.9-9**, main `649beba72560b15c786ff0b6e25b1b2c114edebf`; kandydat 0.40 z PR #82 `d35cd557b9552afc5fe6081bf60220a4cb0df59f`, CI [47367042512](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47367042512) SUCCESS (verify i bwe-cpu), 42 commity przed main i 82 metody testowe koordynatora. Jest to stan kodu lokalnego, nie dowód rozproszonego wykonania hosta. AP-025 pozostaje BLOCKED. Dotychczasowe 96 pakietów, ich statusy, aliasy, kryteria i wersje 0.39–0.40 pozostają niezmienione. Nowy zakres to 36 pakietów PROPOSED; 132 pakiety ogółem. Nie powtarzać wcześniejszych prac tylko ze względu na nową numerację.

### Kolejność i bramka wydajności
Najpierw pomiary rzeczywiste, później komunikacja/cache/kontekst i selekcja testów, następnie skompilowany rdzeń i akceleracja. Zachować Python i instrukcje Markdown/YAML. Nie zakładać, że kod repo jest wykonywany na urządzeniu lub przez hosta ChatGPT; natywny rdzeń wymaga potwierdzonego runtime/transportu. Budżet lokalny nie zmienia limitów dostawcy. Wersje są etapami planu, nie opublikowanymi wydaniami. Zależności i zgody mają pierwszeństwo; dopuszcza się wcześniejszy izolowany pomiar bez scalenia. Cele 54/81 commitów i mnożniki ASM nie są obietnicą wydajności. 

### Przenumerowanie przyszłych etapów
| Dawny zakres | Nowe miejsce |
|---|---|
| 0.41 — kontrolowane uczenie | 0.45.0 (AP-124–126) |
| 0.42 — profile programistyczne i edukacyjne | 0.46.0 (AP-127–129) |
| 0.43 — przenośność i opcjonalny GitLab | 0.47.0 (AP-130–132) |
| 0.44 — wydajność Chat/Work/mobile | 0.41.0–0.44.1 (AP-097–123) |
| 1.0.0-rc.1 / 1.0.0 | Bez zmiany; po bramkach |

### 0.41.0 — Pomiary i profilowanie end-to-end

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-097 | Audyt wąskich gardeł i pomiar bazowy | P0 | PARTIAL | — | Rejestrować obserwowalne czasy ścienne, wywołania, bajty, CI, błędy i zweryfikowane jednostki dla porównywalnych obciążeń. Czas rozumowania niedostępny w hoście oznaczać UNKNOWN, nie szacować jako fakt; nawiązać do AP-010/083/088. |
| AP-098 | Benchmark przepustowości i model Amdahla | P0 | PARTIAL | AP-097 | Zestawy małych, średnich i dużych zadań, cykle 3/9/27; raport mediany, p95, liczebności prób, kosztu i liczby ukończeń z dowodami. Rozdzielić lokalne obliczenia od I/O; 54/81 commitów wyłącznie jako hipotezy do pomiaru, nie gwarancja. |
| AP-099 | Bramka regresji wydajności i jakości | P0 | PARTIAL | AP-098 | Ustalić mierzalne kryteria przed zmianą; porównywalny SHA/host/obciążenie i powtórzenia, zero utraty wymaganych testów, autoryzacji lub dowodów. Zysk niepotwierdzony = NOT_RUN lub PARTIAL. |

### 0.41.1 — Optymalizacja komunikacji i kontekstu

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-100 | Batch Tool Executor | P0 | PARTIAL | AP-097 | Grupować dozwolone odczyty i operacje GitHub przy zachowaniu niezależnych logicznych zadań, CAS, weryfikacji każdej jednostki i limitów dostawcy. Mierzyć round-trips; bez wymyślonych wywołań lub obchodzenia limitów. |
| AP-101 | Smart Repository Cache | P0 | PARTIAL | AP-097 | Cache kompletnych niezmiennych treści repo/SHA/path w autoryzowanym zakresie; kontrola hash, pojemność i invalidacja; HEAD, CI, PR, uprawnienia i releaseId zawsze świeże. Rozwija AP-012/085/088. |
| AP-102 | Adaptive Context Compressor | P0 | PARTIAL | AP-097 | Selekcja kontekstu, streszczenia z referencjami do SHA/ścieżek, deduplikacja oraz zachowanie wymagań i dowodów. Test wierności, bezpieczeństwa i tokenów tylko gdy dostępne obserwacje; rozwija AP-079. |

### 0.41.2 — Przyrostowa analiza i bezpieczna równoległość

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-103 | Incremental Code Analyzer | P1 | PARTIAL | AP-101, AP-102 | Analiza zmienionych symboli i grafu zależności na przypiętym SHA, walidacja kompletności i pełny fallback przy nieznanym wpływie; porównanie wyniku z pełną analizą. |
| AP-104 | Intelligent CI Selector | P1 | PARTIAL | AP-099, AP-103 | Dobierać szybkie lokalne testy według zmiany, zachować obowiązkowe pełne CI i bramki wydania, przy niepewności uruchamiać pełen zestaw. Mierzyć false negatives na historycznych regresjach. |
| AP-105 | Parallel Task Executor i Load Balancer — optymalizacja | P1 | PARTIAL | AP-100, AP-099 | Profilować i grupować niezależne zadania; prawdziwe wykonanie równoległe dopiero po AP-031/033/036/057/067/092 i autoryzacji hosta. Testy 3/6/12/24 lokalnych wykonawców oraz oddzielne realne pomiary, zachować retry i fencing. |

### 0.42.0 — Rust Native Execution Core — projekt i prototyp

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-106 | ADR architektury hybrydowej Python/Rust/C/C++ | P0 | PARTIAL | AP-097, AP-099 | Zidentyfikować gorące ścieżki i rzeczywisty transport uruchomienia; porównać Python, Rust, C/C++, Go dla usługi, WASM. Zachować Markdown/YAML i Python fallback; wybór GO/PARTIAL/NO-GO oparty na pomiarach. |
| AP-107 | Wersjonowany kontrakt Native Core | P1 | PARTIAL | AP-106 | Zdefiniować wejścia/wyjścia, limity, błędy, anulowanie, SHA i deterministyczne wyniki; kompatybilność Python/Rust przez CLI/FFI/IPC tylko w obsługiwanym środowisku, brak dowolnego wykonania z hosta. |
| AP-108 | Rust — prototyp rdzenia obliczeniowego | P1 | PARTIAL | AP-107 | Przenieść wyłącznie zmierzoną ścieżkę (np. parsowanie, haszowanie, graf) do bezpiecznego Rust; testy różnicowe i fuzz, release builds, pomiary całego wywołania z kosztami transferu. |

### 0.42.1 — Integracja natywna i wydania wieloplatformowe

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-109 | Adapter Python i automatyczny fallback | P1 | PARTIAL | AP-108 | Bezpieczne wywołania rdzenia, kontrola wersji i dostępności, timeout, limity RAM, równoważne wyniki i brak niejawnego ponawiania skutków; niedostępny rdzeń wraca do Pythona. |
| AP-110 | C/C++ i Go — ocena wyspecjalizowanych komponentów | P2 | PARTIAL | AP-106, AP-107 | Porównać do istniejących zoptymalizowanych bibliotek C/C++ (SQLite, audio, ONNX) i Go jako opcję usługi; używać tylko legalnych, audytowanych zależności; brak uzasadnionego zysku = NO-GO. |
| AP-111 | Reprodukowalna kompilacja, pakiety i bezpieczeństwo ABI | P1 | PARTIAL | AP-109 | Macierz Linux x86-64/AArch64, opcjonalny Android/Windows według dostępności; SBOM, licencje, SHA, zależności przypięte, sanitizery i testy zgodności. Nie pakować binariów do hosta bez potwierdzonego wsparcia. |

### 0.43.0 — CPU, SIMD i selektywny ASM

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-112 | Profiler CPU i Hardware Capability Matrix | P1 | PARTIAL | AP-097, AP-106 | Wykryć rzeczywiste cechy CPU, instrukcje, architekturę, dostępne API i koszty; oddzielić deklarowaną sprzętową obsługę od wykonanej instrukcji; baseline scalar. |
| AP-113 | SIMD AVX2/NEON i bezpieczne wykrywanie w runtime | P1 | PARTIAL | AP-112, AP-108 | Porównać autowektoryzację, intrinsics i istniejące biblioteki; feature dispatch, scalar fallback, testy wyrównania pamięci, granic i równoważności. |
| AP-114 | ASM x86-64/AArch64 — mikrojądra warunkowe | P2 | PARTIAL | AP-113, AP-099 | Najpierw udokumentować przewagę nad zoptymalizowanym kompilatorem i SIMD; oddzielne ABI, rejestry, alignment, testy różnicowe i fuzz. Nie przepisywać orkiestracji; brak mierzalnego zysku lub niezgodność = NO-GO. |

### 0.43.1 — Dane binarne, dokumenty i audio

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-115 | Przyspieszone parsowanie i kompresja | P1 | PARTIAL | AP-109, AP-113 | Benchmark dużych dokumentów, repozytoriów i danych binarnych; limity rozpakowania, walidacja ścieżek, brak utraty danych, pomiar całego pipeline wraz z I/O. |
| AP-116 | Natywne przetwarzanie audio i SIMD | P2 | PARTIAL | AP-110, AP-113 | Porównać istniejące FFmpeg/SoXR i opcjonalne mikrojądra; zachować parametry audio i jakość, testy widmowe i odsłuch; nie obiecywać odzyskania utraconych częstotliwości. Rozwija AP-020–022. |
| AP-117 | WASM / WASM SIMD — przenośny rdzeń | P2 | PARTIAL | AP-107, AP-108 | Weryfikacja wspieranego runtime, CSP, threads/SIMD, sandbox, limity pamięci i wyniki porównawcze; brak runtime = NOT_RUN, nie przypisywać wykonania aplikacji ChatGPT. |

### 0.44.0 — GPU, NPU i lokalna inferencja

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-118 | ONNX Runtime i profile CPU/GPU/NPU | P1 | PARTIAL | AP-112, AP-106 | Rozszerzyć AP-051–056/093 bez duplikacji modeli; rzeczywisty provider, obsługa operatorów, licencje, SHA, kwantyzacja, RAM, jakość i pomiary. CPU fallback; niedostępny provider = NOT_RUN. |
| AP-119 | GPU compute — Vulkan/CUDA/WebGPU warunkowo | P2 | PROPOSED | AP-118 | Porównać dostępne backendy na legalnym modelu/testowym jądrze; uwzględnić transfer, inicjalizację, energię i pamięć; brak obsługi sprzętu lub hosta = NO-GO dla danej ścieżki. |
| AP-120 | NPU / Android ARM — QNN/NNAPI lub obsługiwany backend | P2 | PROPOSED | AP-118 | Odczytać rzeczywistą dostępność API urządzenia, test autoryzowanego środowiska; wykazać wykonanie i poprawność, nie samą instalację providera. Osobna zgoda dla APK/relay; rozwija EDGE-40/AP-053. |

### 0.44.1 — Adaptacyjny wybór runtime i pomiar mobilny

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-121 | Adaptive Runtime Selector | P1 | PROPOSED | AP-109, AP-112, AP-118 | Dobór Python/Rust/scalar/SIMD/WASM/CPU/GPU/NPU na podstawie realnych możliwości, benchmarków i typu zadania; odtwarzalne decyzje, bezpieczny fallback i jawne powody. |
| AP-122 | Mobile Benchmark i Thermal/Energy Manager | P1 | PARTIAL | AP-121 | Porównanie Chat/Work i dostępnych autoryzowanych urządzeń Android, mediany/p95, RAM, bateria/temperatura tylko przy pomiarze, limity i przerwanie. Zachować wcześniejszy zakres mobilny 0.44. |
| AP-123 | Hybrid Engine — integracyjna bramka wydajności | P0 | PROPOSED | AP-099, AP-104, AP-121, AP-122 | Porównywalne testy end-to-end, stabilność, licencje, bezpieczeństwo, rollback, dokładne CI i przyrost zweryfikowanych jednostek/czas. Włączać wyłącznie zmierzone korzystne backendy; ASM/GPU/NPU mogą pozostać wyłączone. |

### 0.45.0 — Kontrolowane uczenie się procedur — dawny zakres 0.41

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-124 | Rejestr propozycji usprawnień procedur | P1 | PROPOSED | AP-097 | Wersjonowane obserwacje, przyczyna, źródło, dowód i zakres; brak automatycznego podnoszenia uprawnień lub modyfikacji instrukcji bez autoryzacji. |
| AP-125 | Eksperymenty A/B procedur i selekcja strategii | P1 | PROPOSED | AP-124, AP-099 | Porównanie równoważnych zadań i błędów; odporność na nadmierne dopasowanie i regresje, proponowanie kontrolowanych zmian. |
| AP-126 | Kontrolowana promocja i rollback procedur | P1 | PROPOSED | AP-125 | Review, zgodność z regułami, wersjonowanie, testy i oddzielna zgoda na wydanie; możliwość powrotu do poprzedniego profilu. |

### 0.46.0 — Profile programistyczne i edukacyjne — dawny zakres 0.42

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-127 | Profile programowania i naprawy kodu | P1 | PROPOSED | AP-104 | Uzgodnić AP-073–092, nie dublować skills; testować planowanie, TDD, audyt i weryfikację w faktycznie dostępnych integracjach. |
| AP-128 | Profile edukacji i produkcji kursów | P1 | PROPOSED | AP-127 | Uzgodnić AP-060–065/094–096, kontrakty jakości treści, cytowania, GIFT/Moodle, multimedia i checkpointy; testy oddzielne dla domen. |
| AP-129 | Macierz jakości i regresji profili | P1 | PROPOSED | AP-128, AP-126 | Wspólne bramki SKILL-ACCEPTANCE, testy autoryzacji, dowodów i zgodności z hostem; nie liczyć modularizacji jako ponownej realizacji tego samego celu. |

### 0.47.0 — Przenośność integracji i opcjonalny GitLab — dawny zakres 0.43

| ID | Pakiet roboczy | Priorytet | Stan | Bramki / zależności | Kryterium akceptacji |
|---|---|---|---|---|---|
| AP-130 | Kontrakt przenośnych adapterów repozytoriów | P1 | PROPOSED | AP-107 | Zachować GitHub jako domyślny transport; jawne capabilities, identyczność zakresu, readback i CAS, mapowanie błędów oraz test kontraktowy. |
| AP-131 | Opcjonalny adapter GitLab i inne dostępne transporty | P2 | PROPOSED | AP-130 | Integracja tylko przy rzeczywistych narzędziach, autoryzacji i testowym repo; brak dostępu = BLOCKED/HANDOFF_READY, bez fikcyjnych commitów. |
| AP-132 | Macierz E2E i przygotowanie 1.0.0-rc.1 | P0 | PROPOSED | AP-123, AP-126, AP-129, AP-130 | Rozliczyć AP-025/066–068 oraz AP-131 według zakresu (opcjonalny GitLab nie blokuje GitHub), testy hosta, migracja, bezpieczeństwo, licencje, A/B i rollback; osobna zgoda na wydanie. Brak bramek = BLOCKED. |

### Evidence update 2026-12-04 — AP-097–105
AP-097–105 are PARTIAL: published main 31265147bad8c0773a5736fa80a9b2d6c3fa5582 contains local reference implementations, and PR #90 exact head e97e0482dc69798c52332e3e74293b8ec5287649 passed both required jobs in CI 47384559023. Verified artifact 15865476850 contains a synthetic benchmark, not an actual host workload. Further regression/measurement work is in the candidate branch; see PERFORMANCE_BASELINE_041.md. No acceptance or status change for AP-106–132 or AP-025; no new release implied. IDs, dependencies, and acceptance criteria unchanged.

## Evidence checkpoint — 2026-12-06, AP-135/136/140–144

Snapshot main `c2343d83327737e04efee8d3e828b33af2f65fbb`; private plugin 0.43.3-6.3 independently observed at session initialization. Historical #86/#124/#149 closed as superseded, not merged directly. Preserve all original package criteria and host NOT_RUN distinctions. AP-135/136/141/142/143/144 move READY -> PARTIAL only; AP-140 remains PARTIAL. No package is declared DONE by this evidence.

| Package | Integrated evidence | Remaining |
|---|---|---|
| AP-135 (0.43.4) | #272, head 532d61204485df693a9c3a966d5ff0c3079d49fd, CI 47627700308 | #274 VERIFY; full host telemetry acceptance |
| AP-136 (0.43.5) | #273, head e5cff808a46ff86bac83704e553a73ac0aad6a80, CI 47627976748, authenticated smoke 47627976749 | Primary runner/host integration and acceptance |
| AP-140/141 (0.43.6) | #259/#260; historical #124 closed; #86 and #149 closure comments | Complete branch inventory and historical criteria |
| AP-142 (0.43.6) | #266/#267/#268/#269/#270/#271; #271 exact CI 47627351554 and AP116 47627351548 | Full native/host/production acceptance |
| AP-143 (0.43.6) | #268 exact Go CI 47622260287 and core CI 47622260275; guarded fresh-base integration | Combined-main CI and full protection contract |
| AP-144 (0.43.7) | This scoped ledger reconciliation | Full AP-001–183 and host-evidence reconciliation |

No release publication or schedule change in this checkpoint. The session's original observed start was 09:12:58 CET and its deadline 09:57:58 CET; this record does not assert continuous host execution or completion of all planned batches.
