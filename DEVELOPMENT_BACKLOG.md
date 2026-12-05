# Obowiązująca kolejność przyszłych wersji — ROADMAP-RECOVERY-20261205

Decyzja właściciela z 2026-12-05: po audycie odzyskać pominięte i niedokończone funkcje, następnie rozwijać projekt według nowej numeracji. Baza audytu: `33e88547aed5be5ee0fa59e4b0801155813b98e6`, tree `5650d31ff153de2c002dc8f961e3f71c144e1f3f`, wersja źródłowa 0.43.3-1. Zachowano wszystkie AP-001–132 i dodano AP-133–168 (36 nowych pakietów integracyjnych/naprawczych); razem 168 w historycznej rewizji, w tym AP-001 historycznie DONE. Stan nie jest dowodem ukończenia funkcji. Nowe wersje są celami przyszłymi; nie zmieniają tagów, manifestów ani opublikowanych wersji. Kanoniczna kolejka: [UNIFIED_ROADMAP_039_040.json](docs/development/UNIFIED_ROADMAP_039_040.json). Historyczne przypisania zachowane w `previousGroups` i `originalVersion`; oryginalne kryteria, zależności, statusy i aliasy pozostają w JSON. W razie kolizji z historyczną tabelą niżej stosować nowy target i pierwotne bramki. Nie wznawiać zakończonych prac bez dowodu regresji.

**Aktualizacja LIVENESS-REPAIR-20261205:** dodano AP-169–183 (15 pakietów, łącznie 183) i cztery wersje 0.43.3-4–7 przed 0.43.4. [Plan naprawczy](docs/development/LIVENESS_REPAIR_20261205.md). Status READY nie oznacza wykonania.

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

# Kolejka rozwojowa AutoPilot — 2026-12-03
Źródła: main 065a7ff (0.39.3), PR #37 1aa6312 (773 testy, 19 pominiętych, CI 47123806072), PR #36 f0b3d76 (skills i EDGE-40), 872581d (0.38.1), PR #1–37, evaluation.md i publication/README.md. Lista rozpoznanych zaległości, nie dowód ukończenia testów hosta.

## Procedura sesji
Odczytaj aktualny HEAD, PR, CI, ROADMAP.md i ten backlog z autoryzowanego ref. Cel 24 rzeczywistych zweryfikowanych jednostek, nie limit. Wybieraj zadania według zależności; zapisuj i weryfikuj każdą jednostkę. Stosuj concurrency.md: osobny stan i warunkowy zapis. DONE wymaga dowodu; test nieprzeprowadzony = NOT_RUN. Nie mieszaj wersji. Scalenie, publikacja, infrastruktura i delegacja wymagają rzeczywistej dostępności i osobnej zgody. Nie zakładaj dostępu do innych rozmów.

## 0.39.x
| ID | Wersja | Kryterium akceptacji |
|---|---|---|
| R39-01 | 0.39.4 | Review PR #37, aktualna baza, CI na uzgodnionym drzewie. |
| R39-02 | 0.39.4 | Przeniesienie 872581d: kanoniczne operacje, zastrzeżone repo/ci/plugin także bez kropki; testy. |
| R39-03 | 0.39.4 | Autoryzowane scalenie, deterministyczny ZIP, expected_release_id, prywatna aktualizacja i odczyt. |
| R39-04 | 0.39.5 | Prawdziwy harmonogram NATIVE/FALLBACK/DIRECT_GITHUB, wykonanie po inicjalizacji, retry generowania/zapisu. |
| R39-05 | 0.39.5 | Test 3/6+ rozmów, osobne/wspólne ref, izolacja, CAS i deduplikacja; no-op probe niejednoznaczny. |
| R39-06 | 0.39.5 | Konflikt, timeout po zapisie, restart, Retry-After, limit prób, trwałość dowodów i terminu. |
| R39-07 | 0.39.5 | LIVE-STATUS/LIVE-CLOCK, TIME/HYBRID, mobilny raport i pomiar rzeczywistych sesji. |
| R39-08 | 0.39.6 | Realny Read Aloud Chrome/Brave/Work: potwierdzony dozwolony eksport, responseId, plik, SHA, zgodność audio. |
| R39-09 | 0.39.6 | Realny BrowserAct Cloud v3: autoryzowany job, transfer, receipt i odzyskiwanie bez duplikacji. |
| R39-10 | 0.39.6 | Piper PL: legalny model, jakość, tempo/pauzy, MP3 CBR 320 kb/s, SoXR VHQ; FFprobe przy żądanych WAV/FLAC/AAC. |
| R39-11 | 0.39.7 | Legalne wytrenowane wagi HiFi-GAN BWE ONNX, kontrakt tensorów, A/B SoXR, rzeczywiste pasmo i koszt. |
| R39-12 | 0.39.7 | CPU i dostępne providery BWE, bezpieczeństwo modeli, RAM i fallback; upsampling nie odtwarza informacji. |
| R39-13 | 0.39.8 | Audyt runnera, locków, prywatnych plików, kompatybilności checkpointu i awarii procesów. |
| R39-14 | 0.39.9 | E2E i A/B rzeczywistych hostów, decyzja stabilności. |

## 0.40.x — audyt i koordynacja wieloinstancyjna
Zachowaj audyt skills i EDGE-40 w PR #36. Numery są planem. Preferowany prywatny rejestr transakcyjny, API/MCP po osobnej zgodzie. Julia/Dot opcjonalna; nie zakładaj API, kontroli innych rozmów ani dostępności limitów.
| ID | Wersja | Kryterium akceptacji |
|---|---|---|
| C40-01 | 0.40.0 | Uzgodnij PR #36 z main po 0.39.4 i pełne CI. |
| C40-02 | 0.40.0 | Audyt skills: frontmatter, referencje, nieosiągalne pliki, parser i false positives. |
| C40-03 | 0.40.0 | ADR: zagrożenia, prywatność, zakres zasobów, PostgreSQL/API/MCP vs GitHub CAS, GO/PARTIAL/NO-GO. |
| C40-04 | 0.40.0 | Session Registry: logiczna sesja i wykonawca, trwały niejawny ID, izolacja. |
| C40-05 | 0.40.0 | Task Registry: operationKey zasobu i celu, zależności, dowody, deduplikacja. |
| C40-06 | 0.40.0 | Task Dispatcher: atomowy claim, kolejka, test 3/6/12 wykonawców. |
| C40-07 | 0.40.0 | Resource Lock Manager: repo/ref/path/PR/plugin-release, ustalony porządek blokad. |
| C40-08 | 0.40.0 | Minimalne prawa, izolacja projektów, walidacja żądań, brak sekretów w logach. |
| C40-09 | 0.40.1 | Lease Manager: czas serwera, atomowe przedłużanie i wygaśnięcie. |
| C40-10 | 0.40.1 | Fencing token: monotoniczna generacja i faktyczne odrzucanie stale writer; brak obietnicy przy bypass. |
| C40-11 | 0.40.1 | Heartbeat z rzeczywistych obserwacji, detekcja porzuconego wykonawcy. |
| C40-12 | 0.40.1 | Recovery Manager: uzgodnienie commit/CI/skutków przed claim, zachowanie prób i terminu. |
| C40-13 | 0.40.1 | Deadlock Detector: graf oczekiwania, deterministyczne rozwiązywanie cyklu. |
| C40-14 | 0.40.1 | Conflict Resolver: readback, świeży HEAD, replan, test stale writer, bez force. |
| C40-15 | 0.40.2 | Julia Bridge: audyt rzeczywistych możliwości Julia/Dot i dozwolonych kanałów; brak API = fallback. |
| C40-16 | 0.40.2 | Kontrakt task/claim/receipt/heartbeat, wersjonowanie, idempotencja, uprawnienia. |
| C40-17 | 0.40.2 | Adapter Julia: nadzór i raport przez potwierdzony interfejs, test awarii. |
| C40-18 | 0.40.2 | Event Bus: trwałe zdarzenia, deduplikacja, porządek zasobu, odtworzenie. |
| C40-19 | 0.40.3 | Work/Codex: potwierdzona delegacja, scope, sessionId, operationKey, revision, receipt. |
| C40-20 | 0.40.3 | Fallback bez Julii: niezależny wykonawca, izolowana gałąź, rejestr jeśli dostępny. |
| C40-21 | 0.40.4 | Priority Scheduler: priorytet, zależności, starzenie, test braku głodzenia. |
| C40-22 | 0.40.4 | Load Balancer: adaptacja, testy 3/6/12/24 symulowanych wykonawców, limity rzeczywiste osobno. |
| C40-23 | 0.40.4 | Quota Manager: obserwowany limit dostawcy i Retry-After, bez obchodzenia limitów. |
| C40-24 | 0.40.4 | Global Dashboard: projekty, sesje, kolejki, konflikty, dowody commit/CI, opóźnienie. |
| C40-25 | 0.40.5 | Testy awarii, restartów, konkurencji, stale lease, duplicate receipt, niedostępnego koordynatora; benchmark i bezpieczeństwo. |
| C40-26 | 0.40.5 | Pilotaż 3 rzeczywistych autoryzowanych sesji, potem 6+ jeśli host pozwala. |
| C40-27 | 0.40.6 | Migracja, kompatybilność, plan wycofania, dowody CI i warunkowe wydanie. |

## EDGE-40 — plan z PR #36
Pełne kryteria w ROADMAP.md gałęzi feat/0.40-skill-audit. Brak dowodu uruchomienia na tablecie.
| ID | Zakres |
|---|---|
| EDGE-40-01 | Host: skill, Apps SDK/MCP, Chat, Work, przeglądarka, Android. |
| EDGE-40-02 | HardwareDetector: WASM/SIMD/threads, WebGPU/WebNN, CSP, RAM. |
| EDGE-40-03 | Minimalny WebRuntime, syntetyczny model, rzeczywisty provider i tolerancja. |
| EDGE-40-04 | ModelManager: źródła, licencje, SHA, opset, kwantyzacja, cache. |
| EDGE-40-05 | Jina Code, BGE-M3/Reranker, MiniLM, Qwen/Coder, Florence-2, Piper PL, HiFi-GAN, NovaSR, LavaSR, DeepFilterNet, Whisper, Silero VAD. |
| EDGE-40-06 | Benchmark rzeczywistego tabletu: latencja, RAM, energia/temperatura tylko przy pomiarze. |
| EDGE-40-07 | Opcjonalny AndroidRuntime APK: ARM/NEON/XNNPACK, QNN, GPU/NPU warunkowo; osobna zgoda. |
| EDGE-40-08 | AdaptiveScheduler, ThermalManager, RuntimeFallback. |
| EDGE-40-09 | Embeddingi, pamięć, CI, narracja i audio z AutoPilot. |
| EDGE-40-10 | Bezpieczeństwo, błędy, anulowanie, fallback, GO/PARTIAL/NO-GO. |

## Starsze linie: obowiązkowy zakres 0.39.5, nie cofanie wersji

L-01..L-07 przeniesiono do zakresu 0.39.5 na wyraźne polecenie użytkownika. Szczegóły i 24 kryteria robocze: [LEGACY_0395.md](docs/development/LEGACY_0395.md). Macierz dowodów: [HOST_EVALUATION.md](docs/verification/HOST_EVALUATION.md).
| ID | Linia | Kryterium |
|---|---|---|
| L-01 | 0.12–0.16 | E01–E28 rzeczywista ciągłość, konflikty, awarie, zakres, wznawianie. |
| L-02 | 0.17–0.19 | E29–E46 checkpoint, zależności, adaptacja N±1 i aktualny domyślny cel 24. |
| L-03 | 0.20–0.24 | E47–E82 integracje, VERBOSE, deduplikacja; Android E54–58 z pomiarami. |
| L-04 | 0.25–0.28 | E83–E128 portfel, bezpieczeństwo, bootstrap, odczyty SHA, inicjalizacja; A/B. |
| L-05 | 0.29–0.32 | E129–E174 rejestr, mapa, selekcja kontekstu, ranking; pomiary. |
| L-06 | 0.33–0.36 | E175 i dalsze scenariusze do końca 0.36: tryby, zakres, ciągłość, CI, review. |
| L-07 | 0.37–0.38 | Bramki wydania, pamięć i Chat/Work; rzeczywiste potwierdzenia, pomiary tylko z dowodami. |
| L-08 | 0.38.1 | Odnaleziony niescalony 872581d, przeniesienie R39-02. |
| L-09 | 0.28+ | Publiczny katalog: wydawca, 4 URL HTTPS, kraje/commerce, PNG, host, portal; osobna decyzja właściciela. |
| L-10 | 0.1x–0.3x | Macierz wszystkich E01–ostatni identyfikator evaluation.md: środowisko, SHA, wynik, dowód lub NOT_RUN. |

## Dalsza roadmapa
Aktualna kolejność: 0.41 pomiary i optymalizacja przepustowości, 0.42 rdzeń natywny, 0.43 CPU/SIMD/ASM/WASM, 0.44 GPU/NPU/ONNX i adaptacyjny runtime; 0.45 kontrolowane uczenie się procedur i portfel (dawne 0.41), 0.46 profile programistyczne/edukacyjne (dawne 0.42), 0.47 przenośność i opcjonalny GitLab (dawne 0.43); 1.0 RC testy integracyjne, licencje i A/B; 1.0 audyt końcowy. Zachowany zakres wcześniejszego 0.44 w etapach 0.41–0.44.


## Ujednolicona numeracja AP-001–AP-096 (projekt reorganizacji)
Zobacz [jednolitą kolejkę 0.39–0.40](docs/development/UNIFIED_ROADMAP_039_040.md) i [rejestr JSON](docs/development/UNIFIED_ROADMAP_039_040.json). Po zatwierdzeniu stosować AP-ID jako nadrzędne identyfikatory pakietów roboczych. Wszystkie stare ID, szczegółowe kryteria, historia i bramki wydawnicze pozostają zachowane; reorganizacja nie jest dowodem ukończenia ani zgodą na publikację, scalenie lub nowe harmonogramy.

## Integracja mObywatel i przeglądarka
AP-046 pozostaje kontraktem bazowym AB-22. Nowe AP-069–072 w etapie 0.40.4 rozwijają autoryzowanego klienta, osadzoną przeglądarkę Via-style, ograniczone publiczne capabilities oraz pilotaż. [Backlog AB-01–36](https://github.com/bartoszruta26-droid/mObywatel-2.0/blob/70857205dd1aa48f95033ad74ce7135ae8131a73/docs/AUTOPILOT_ANDROID_BRIDGE_BACKLOG.md). Nie zmieniać statusów starszych zadań, nie zakładać bezpośredniego dostępu hosta do Androida ani licencji na pełny kod Via.

## Modularizacja 24 skills AutoPilot

Dopisano AP-073–AP-096 do [jednolitej roadmapy](docs/development/UNIFIED_ROADMAP_039_040.md) i jej rejestru JSON. Zachowano wszystkie AP-001–AP-072 oraz stare aliasy. Nowe pakiety mają priorytety P0–P2, kryteria akceptacji, zależności i stan PROPOSED. Wspólna bramka SKILL-ACCEPTANCE wymaga zachowania kompatybilności github-batch-operator, bezpieczeństwa, dowodów, testów i rzeczywistej dostępności hosta. Nie oznacza wdrożenia ani zgody na publikację.

| Wydanie | Nowe pakiety | Skills |
|---|---|---|
| 0.40.0 | AP-073–AP-076 | autopilot-orchestrator, plugin-discovery-engine, skill-optimizer, skill-generator |
| 0.40.1 | AP-077–AP-080 | autonomous-task-loop, persistent-memory-manager, context-budget-manager, adaptive-reasoning |
| 0.40.2 | AP-081–AP-084 | self-healing-engine, scheduler-recovery, live-telemetry-engine, automatic-test-engine |
| 0.40.3 | AP-085–AP-088 | repository-intelligence, deep-code-auditor, release-manager, performance-optimizer |
| 0.40.4 | AP-089–AP-092 | application-bridge, browser-operator, plugin-composer, parallel-task-manager |
| 0.40.6 | AP-093–AP-093 | onnx-runtime-manager |
| 0.40.8 | AP-094–AP-096 | multimedia-production, course-production-engine, knowledge-research-engine |

## AP-097–AP-132 — zatwierdzona kolejka wydajności i architektury hybrydowej
36 nowych pakietów PROPOSED, 132 pakiety łącznie. Szczegóły: [MD](docs/development/UNIFIED_ROADMAP_039_040.md), [JSON](docs/development/UNIFIED_ROADMAP_039_040.json). Stare 96 ID niezmienione. Etapy 0.40.0–0.40.9 nie są przesuwane. Dopuszczalna praca pomiarowa na izolowanej gałęzi wcześniej, ale bez omijania bramek integracyjnych. Zadania optymalizacyjne nie obniżają wymagań dowodowych; nie deklarować osiągniętej wydajności bez benchmarków.

| Wersja | Zakres | Identyfikatory | Pakiety |
|---|---|---|---:|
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


## P0 — 0.42.1: CI-WAIT-RESUME (AP-084/AP-077/AP-087)

Polecenie właściciela z 2026-12-05: po commicie automatycznie czekać na CI, ponawiać odczyt i kontynuować bez interwencji użytkownika. Zakres obowiązkowy najbliższego wydania; wszystkie poniższe podzadania PLANNED, nie IMPLEMENTED. Nie usuwać starszych zadań ani nie zmieniać głównej numeracji AP.

| ID | Kryterium akceptacji |
|---|---|
| CI-WAIT-01 | Stan WAIT_CI po potwierdzonym zapisie; odróżniać brak oczekiwanego przebiegu (oczekiwanie na rejestrację), queued, in_progress, completed i nieznany stan. |
| CI-WAIT-02 | Przed oczekiwaniem utrwalić repo/ref, PR, pełny HEAD i tree SHA, wymagane workflow/jobs, identyfikatory run/attempt, stan kolejki, ostatni odczyt, licznik prób i pierwotny deadline. |
| CI-WAIT-03 | Domyślny odstęp odczytu 15 s, adaptacyjnie 30/60 s, respektować Retry-After i rzeczywiste limity; bez aktywnego spinu i bez sztucznych operacji. Konfigurowalny limit prób (propozycja 12 kolejnych odczytów), nie zastępuje limitu sesji. |
| CI-WAIT-04 | Rzeczywista pauza tylko w potwierdzonym wykonawcy z timerem; w Chat bez takiej możliwości wykonywać niezależne READY zadania na izolowanych ref i ponownie odczytać CI, nie udawać upływu czasu. |
| CI-WAIT-05 | Nie modyfikować testowanego ref i nie zaliczać starego SHA, obcej próby, niepełnej macierzy lub pominiętych wymaganych jobów. Ponownie sprawdzić aktualność HEAD przed decyzją. |
| CI-WAIT-06 | Po sukcesie wszystkich wymaganych kontroli automatycznie VERIFY -> DONE (jeśli pozostałe kryteria spełnione) -> SELECT_NEXT -> ACT. Bez nowej komendy użytkownika w aktywnej sesji. |
| CI-WAIT-07 | Po failure: odczytać faktyczne logi, rozpoznać przyczynę, wykonać do 3 uzasadnionych prób naprawy, zapisać nowy commit i ponownie wejść w WAIT_CI dla nowego SHA. Cancelled, timed_out i action_required nie są sukcesem. |
| CI-WAIT-08 | Budżet 32 min od przyjęcia komendy lub jawnie oznaczonej pierwszej obserwacji; 180 s na commit, rezerwa na zapis. Oczekiwanie wliczać do limitu; nie resetować terminu i nie przedłużać przy ponowieniu. |
| CI-WAIT-09 | Po wyczerpaniu czasu/odczytów, braku timera, limicie API lub zakończeniu sesji zapisać PENDING_CI, nextCheckAt jeśli znany, i następny krok; wznowić z istniejącego autoryzowanego harmonogramu lub zweryfikowanego zdarzenia CI, jeśli rzeczywiście dostępne. Nie tworzyć nowych harmonogramów bez zgody. |
| CI-WAIT-10 | Idempotentne wznowienie z checkpointu, ponowny odczyt ref/run przed mutacją, CAS/lock i brak podwójnego commitu przy restarcie lub konkurencyjnych sesjach. |
| CI-WAIT-11 | Wszystkie komunikaty z rzeczywistym czasem ISO 8601 i strefą lub TIME_UNKNOWN: WAIT_CI, RECHECK_CI, CI_PASS, CI_FAIL, RESUME, TIME_END/PENDING_CI. Raport odróżnia nowe commity, poprzednie dowody i brak weryfikacji. |
| CI-WAIT-12 | Testy jednostkowe z kontrolowanym zegarem, integracyjne lokalnego runnera i rzeczywisty test GitHub z opóźnionym CI (queued -> in_progress -> success -> następny commit bez interwencji); test awarii, braku workflow, zmiany SHA, timeout, 429/Retry-After, restartu, wyczerpania budżetu i braku timera. |

Wdrożyć spójnie w runnerze, canonical github-batch-operator, autonomous-task-loop, automatic-test-engine, scheduler-recovery i live-telemetry-engine; testy pakietu i zgodności z polityką czasu. Scalenie/publikacja nadal wymagają właściwej autoryzacji; brak potwierdzenia CI nie jest podstawą do obejścia bramki wydania.
