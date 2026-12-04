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
