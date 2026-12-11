# Nowa lista prac GitHub AutoPilot — propozycja priorytetów 2026-12-10

## Zakres i stan wyjściowy

Plan porządkuje istniejące AP-001–183, nie zmienia ich kanonicznych identyfikatorów, zależności, statusów, kryteriów ani numeracji wersji. Nie tworzy drugiej kolejki wykonawczej. Źródło nadrzędne: [UNIFIED_ROADMAP_039_040.json](UNIFIED_ROADMAP_039_040.json), [ROADMAP.md](../../ROADMAP.md), [DEVELOPMENT_BACKLOG.md](../../DEVELOPMENT_BACKLOG.md) oraz [AGENTS.md](../../AGENTS.md).

Baza audytu: `f4dfd259f8685f20fbabb5b03ebf8ca8471b8ea7`; źródłowa wersja 0.43.3-6.14; prywatna wtyczka 0.43.3-6.12. Kanoniczny JSON blob: `2044097e6b5532a5f56b112241320150f3c2942f`.

Historyczne statusy: DONE=1, PARTIAL=103, REVIEW=1, READY=56, BLOCKED=2, PROPOSED=19, CONDITIONAL=1. Łącznie 183; AP-001 zachowany jako historyczne DONE. Nie jest to ponowna akceptacja wszystkich pakietów.

Otwarte PR w snapshotcie: #354 (kompatybilność wydania zaliczona, pełne CI oczekuje), #331, #333, #335 (wymagają trójstronnego uzgodnienia). #346–352 i #334/#341/#353 scalone. Odczytać aktualny stan przed podjęciem pracy. Aktualizacja prywatnej wtyczki pozostaje osobnym krokiem po zweryfikowaniu pakietu; brak dowodu nowego release ID.

## Tryb pracy i dwie niezależne ścieżki

Tor A (audyt źródła i wydania): odczyt GitHub, stan PR, manifesty, zgodność pakietu, dowody CI i porównanie historycznych statusów. Tor B (QA i pomiary): lokalne testy/fixture, analiza opóźnień i pomiar porównawczy, dokumentacja Context7. Rozłączne artefakty i zakresy; współbieżność tylko przy rzeczywiście dostępnych wykonawcach i potwierdzonym dostarczaniu wyników. Nie uruchamiać nowych usług ani agentów bez autoryzacji; w razie braku możliwości wykonać odczyty szeregowo. Replit: brak pasującego istniejącego projektu w odczycie 2026-12-10. Plugin Creator: odczyt wersji i pakietu; zapis tylko po odpowiedniej zgodzie i bramce wydania.

Etapy 01–10 to kolejność priorytetów dla sesji, nie zastępują pierwotnego grafu zależności. Przy brakującym warunku oznaczyć zadanie BLOCKED/PENDING i rozliczyć dowód; wcześniejszy etap nie ma prawa omijać zależności z późniejszego. Każdy etap obejmuje wiele historycznych AP. Nie zmieniać dotychczasowych limitów, zakresów, reguł wydawniczych ani uprawnień. Raportować tylko rzeczywiste wyniki, nie liczyć planu jako wykonania.

## Dziesięć etapów

| Etap | Priorytet | Pakiety historyczne | Zakres |
|---|---|---:|---|
| 01 | P0 | 8 | Odzyskanie wydań, PR i dowodów |
| 02 | P0 | 19 | Minimalny start i niezawodność sesji |
| 03 | P0 | 7 | CI, kontrolowane wznowienie i harmonogramy |
| 04 | P0/P1 | 12 | Pomiary i redukcja kosztów |
| 05 | P1 | 38 | Akceptacja hosta, biblioteka skills i koordynacja |
| 06 | P1 | 31 | Integracje aplikacyjne i zgodność kontraktów |
| 07 | P2 | 29 | Runtime lokalny i sprzęt |
| 08 | P2 | 18 | Profile specjalistyczne i przenośność |
| 09 | P2 | 10 | Artefakty, narracja i audio |
| 10 | P1 po zależnościach | 11 | Stabilizacja i wydanie |

### 01. Odzyskanie wydań, PR i dowodów

1. Sprawdzić końcowe CI #354 i zachować instrukcję WebSocket 15/16; bez ponawiania skutecznych zapisów.
2. Zweryfikować zgodność manifestów, wszystkich 77 ścieżek i pakietu 0.43.3-6.14, a po odrębnej zgodzie odczytać wynik aktualizacji Plugin Creator.
3. Uzgodnić #331, #333 i #335 trójstronnie z aktualnym main; odzyskać unikalne zmiany bez cofania już scalonych poprawek.
4. Rozliczyć AP-001–183 według dowodów; zachować historyczne DONE, pierwotne kryteria, aliasy, zależności i historię statusów.
5. Dopiero po pełnych bramkach aktualizować źródło, pakiet, rejestr oraz dokumentację wydania.

**Kryterium odbioru:** Exact SHA/tree, wymagane CI, pełna zgodność pakietu, niezależny readback; aktualizacja konta nie jest dowodem akceptacji hosta.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-001 | DONE | Weryfikacja ZIP i prywatna publikacja -6 | — | 0.39.5-6 |
| AP-003 | REVIEW | Przegląd zachowania wcześniejszych wydań 0.39.4 | — | 0.43.4 |
| AP-140 | PARTIAL | Inwentaryzacja wszystkich otwartych PR i gałęzi | — | 0.43.6 |
| AP-141 | PARTIAL | Odzyskanie historycznych zmian 0.39–0.40 | AP-140 | 0.43.6 |
| AP-142 | PARTIAL | Odzyskanie niezintegrowanych zmian 0.41–0.44 | AP-140 | 0.43.6 |
| AP-143 | PARTIAL | Kontrola regresji przy scalaniu starych gałęzi | AP-139, AP-141, AP-142 | 0.43.6 |
| AP-144 | PARTIAL | Aktualizacja rejestru AP i dowodów | AP-140 | 0.43.7 |
| AP-150 | READY | Uzgodnienie źródła, pakietu i rejestrów wydań | AP-143, AP-144 | 0.43.8 |

### 02. Minimalny start i niezawodność sesji

1. Zmierz start i czas do pierwszego użytecznego wyniku na obecnym profilu.
2. Ograniczyć powtarzanie inicjalizacji, odczytów niezmiennych instrukcji i zbędnej diagnostyki; zachować wymagane kontrole.
3. Uzgodnić restart, nieznany skutek i stan kolejki bez duplikacji zmian; zachować pierwotny deadline i checkpoint.
4. Sprawdzić przypadki awarii, konfliktów, Retry-After, zatrzymania i wznowienia na lokalnych testach oraz rzeczywistym autoryzowanym hoście.
5. Ujednolicić telemetrię w dostępnych trybach; nie fabrykować heartbeat, czasu ani aktywnego wykonawcy.

**Kryterium odbioru:** Regresje lokalne plus obserwacja rzeczywistej sesji; brak utraty zakresu, stanu lub zgód.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-004 | PARTIAL | Ciągłość, wznowienie i harmonogramy | — | 0.43.4 |
| AP-005 | PARTIAL | Adaptacja celu i integralność kolejki | — | 0.43.4 |
| AP-007 | PARTIAL | Konflikty, awarie i Retry-After | — | 0.43.4 |
| AP-023 | PARTIAL | Audyt runnera, locków i checkpointów | — | 0.43.4 |
| AP-133 | PARTIAL | Integracja DEFAULT-PROFILE-V2 z runnerem | — | 0.43.4 |
| AP-134 | PARTIAL | Trwałe wznowienie runnera i oryginalnego budżetu | AP-133 | 0.43.4 |
| AP-135 | PARTIAL | Telemetria V6 i zgodność punktów wejścia | AP-133, AP-134 | 0.43.4 |
| AP-169 | PARTIAL | FAST-BOOT | — | 0.43.3-4 |
| AP-170 | PARTIAL | SMART-CACHE | AP-169 | 0.43.3-4 |
| AP-171 | PARTIAL | LAZY-LOADING | AP-169 | 0.43.3-4 |
| AP-172 | PARTIAL | CONTEXT-COMPACTOR | AP-169 | 0.43.3-4 |
| AP-173 | PARTIAL | ANTI-STALL | — | 0.43.3-5 |
| AP-174 | PARTIAL | DIRECT-FALLBACK | AP-173 | 0.43.3-5 |
| AP-175 | PARTIAL | CIRCUIT-BREAKER | AP-173 | 0.43.3-5 |
| AP-176 | PARTIAL | LIVE-STREAM | AP-173 | 0.43.3-5 |
| AP-177 | PARTIAL | FINAL-GATE | — | 0.43.3-6 |
| AP-178 | PARTIAL | MICRO-BATCH | AP-177 | 0.43.3-6 |
| AP-179 | PARTIAL | ADAPTIVE-REASONING | AP-177 | 0.43.3-6 |
| AP-180 | PARTIAL | AUTO-RECOVERY | AP-177, AP-178 | 0.43.3-6 |

### 03. CI, kontrolowane wznowienie i harmonogramy

1. Rozdzielić awarie infrastruktury CI od regresji kodu; udokumentować powtarzające się opóźnienie FFmpeg.
2. Sprawdzić związanie wyniku CI z pełnym SHA, workflow, job, run i attempt.
3. Testować pending/fail/pass, przerwę sesji i niepewny wynik bez ponowienia możliwego zapisu.
4. Zbadać tylko dostępne autoryzowane mechanizmy harmonogramów i lokalnego wykonawcy; nie zakładać, że skill zapewnia timer.
5. Sprawdzić, czy niezależne odczyty i testy mogą przebiegać równolegle; zmiany wspólnego main tylko szeregowo.

**Kryterium odbioru:** Kontrole CI nie są pomijane, próby ograniczone, brak fikcyjnego DONE; host bez odpowiedniej możliwości = NOT_RUN/BLOCKED.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-013 | PARTIAL | Diagnostyka CI i przegląd kodu | — | 0.43.5 |
| AP-136 | PARTIAL | CI-WAIT w podstawowym CLI i runnerze | AP-134 | 0.43.5 |
| AP-137 | READY | Kontynuacja po CI i naprawa błędów | AP-136 | 0.43.5 |
| AP-138 | READY | Rzeczywiste CI i migracja harmonogramów | AP-135, AP-137 | 0.43.5 |
| AP-139 | PARTIAL | Diagnostyka kompatybilności i bramka przed scaleniem | — | 0.43.5 |
| AP-181 | PARTIAL | ASYNC-WORKER | AP-180 | 0.43.3-7 |
| AP-182 | PARTIAL | NONBLOCKING-CI | AP-178, AP-180 | 0.43.3-7 |

### 04. Pomiary i redukcja kosztów

1. Zbudować porównywalną bazę pomiarową ChatGPT+GitHub kontra ChatGPT+AutoPilot; te same zadania i zakres.
2. Mierzyć liczbę wywołań, czas do pierwszego użytecznego wyniku, czas końcowy, p50/p95 i liczbę zweryfikowanych jednostek.
3. Rozliczyć już scalone optymalizacje odczytów, planera, profilera i benchmarków #348–351.
4. Ocenić cache, kontekst, przyrostową analizę oraz wybór wczesnych testów bez zastępowania obowiązkowego CI.
5. Cele robocze do potwierdzenia po baseline: 20% mniej zbędnych odczytów, 15% krótszy czas do pierwszego wyniku, żadnej utraty pokrycia.

**Kryterium odbioru:** Minimum trzy porównywalne pary pomiarów, pełne dane i zachowane wyniki; AP-161 dopiero po AP-154.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-012 | PARTIAL | Mapa repozytorium, odczyty, cache i kontekst | — | 0.43.7 |
| AP-097 | PARTIAL | Audyt wąskich gardeł i pomiar bazowy | — | 0.45.0 |
| AP-098 | PARTIAL | Benchmark przepustowości i model Amdahla | AP-097 | 0.45.0 |
| AP-099 | PARTIAL | Bramka regresji wydajności i jakości | AP-098 | 0.45.0 |
| AP-100 | PARTIAL | Batch Tool Executor | AP-097 | 0.45.1 |
| AP-101 | PARTIAL | Smart Repository Cache | AP-097 | 0.45.1 |
| AP-102 | PARTIAL | Adaptive Context Compressor | AP-097 | 0.45.1 |
| AP-103 | PARTIAL | Incremental Code Analyzer | AP-101, AP-102 | 0.45.1 |
| AP-104 | PARTIAL | Intelligent CI Selector | AP-099, AP-103 | 0.45.1 |
| AP-105 | PARTIAL | Parallel Task Executor i Load Balancer — optymalizacja | AP-100, AP-099 | 0.45.1 |
| AP-161 | READY | Pomiar całej sesji i rzeczywistej przepustowości | AP-154 | 0.45.0 |
| AP-183 | PARTIAL | PERFORMANCE-PROFILER | AP-169, AP-173, AP-177 | 0.43.3-7 |

### 05. Akceptacja hosta, biblioteka skills i koordynacja

1. Rozliczyć macierz E01–E447 i braki H1–H5; nie traktować NOT_RUN jako usterki ani zielonego CI jako dowodu hosta.
2. Zbadać zgodność 24 modularnych skills i dokumentacji z rzeczywistymi narzędziami, zakresami oraz zgodami.
3. Przetestować dwie niezależne, autoryzowane jednostki QA na rozłącznych źródłach w odizolowanych środowiskach, o ile host udostępnia taką możliwość.
4. Zachować jeden kanoniczny rejestr zadań i dowodów; sprawdzić konflikty, duplikaty, czytelność raportów i granice uprawnień.
5. W kolejnych autoryzowanych testach rozszerzyć pilotaż do historycznych scenariuszy 3 i 6+ sesji tylko po wykazanej izolacji; bez obietnicy autonomicznej pracy.

**Kryterium odbioru:** Dowody rzeczywistych hostów, rozłączne zakresy, niezależna weryfikacja; zachowane AP-006/015/148/154.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-006 | PARTIAL | Test współbieżności 3 i 6+ rzeczywistych sesji | — | 0.43.7 |
| AP-008 | PARTIAL | Zakres, uprawnienia, zgody i tryby | — | 0.43.7 |
| AP-009 | PARTIAL | Integracje i bezpieczny bootstrap | — | 0.43.7 |
| AP-010 | PARTIAL | Raporty mobilne i pomiary rzeczywistych sesji | — | 0.43.7 |
| AP-011 | PARTIAL | Portfel i wybór kolejnego zadania | — | 0.43.7 |
| AP-014 | PARTIAL | Pamięć projektowa i kontrolowany handoff Chat/Work | — | 0.43.7 |
| AP-015 | PARTIAL | Rozliczenie macierzy E01–E447 i 38 braków | AP-004, AP-005, AP-006, AP-007, AP-008, AP-009, AP-010, AP-011, AP-012, AP-013, AP-014 | 0.43.7 |
| AP-145 | READY | H1: rzeczywiste testy ciągłości | AP-137 | 0.43.7 |
| AP-146 | READY | H2–H3: zakres, zgody i wykrywanie integracji | — | 0.43.7 |
| AP-147 | READY | H4–H5: Android, raporty i kontekst | — | 0.43.7 |
| AP-148 | READY | Macierz E01–E447 na rzeczywistych hostach | AP-145, AP-146, AP-147 | 0.43.7 |
| AP-154 | READY | E2E równoległych sesji i zgodność mobilna | AP-138, AP-148 | 0.43.10 |
| AP-030 | PARTIAL | Session Registry i Task Registry | AP-028 | 0.44.1 |
| AP-031 | PARTIAL | Task Dispatcher i atomowy claim | AP-030 | 0.44.1 |
| AP-032 | PARTIAL | Resource Lock Manager i minimalne uprawnienia | AP-030 | 0.44.1 |
| AP-033 | READY | Lease Manager i fencing tokens | AP-032 | 0.44.1 |
| AP-034 | PARTIAL | Heartbeat i rozproszony Recovery | AP-033 | 0.44.1 |
| AP-035 | READY | Deadlock Detector i Conflict Resolver | AP-033 | 0.44.1 |
| AP-073 | PARTIAL | Skill: autopilot-orchestrator | AP-026, AP-028 | 0.44.0 |
| AP-074 | PARTIAL | Skill: plugin-discovery-engine | AP-029, AP-073 | 0.44.0 |
| AP-075 | PARTIAL | Skill: skill-optimizer | AP-027, AP-073 | 0.44.0 |
| AP-076 | PARTIAL | Skill: skill-generator | AP-075 | 0.44.0 |
| AP-077 | PARTIAL | Skill: autonomous-task-loop | AP-030, AP-031, AP-073 | 0.44.1 |
| AP-078 | PARTIAL | Skill: persistent-memory-manager | AP-030, AP-032, AP-077 | 0.44.1 |
| AP-079 | PARTIAL | Skill: context-budget-manager | AP-073, AP-078 | 0.44.1 |
| AP-080 | PARTIAL | Skill: adaptive-reasoning | AP-073, AP-079 | 0.44.1 |
| AP-081 | PARTIAL | Skill: self-healing-engine | AP-034, AP-035, AP-077 | 0.44.1 |
| AP-082 | PARTIAL | Skill: scheduler-recovery | AP-033, AP-078, AP-081 | 0.44.1 |
| AP-083 | PARTIAL | Skill: live-telemetry-engine | AP-073, AP-077 | 0.44.1 |
| AP-084 | PARTIAL | Skill: automatic-test-engine | AP-075, AP-081 | 0.44.1 |
| AP-085 | PARTIAL | Skill: repository-intelligence | AP-079, AP-084 | 0.44.1 |
| AP-086 | PARTIAL | Skill: deep-code-auditor | AP-084, AP-085 | 0.44.1 |
| AP-087 | PARTIAL | Skill: release-manager | AP-084, AP-086 | 0.44.1 |
| AP-088 | PARTIAL | Skill: performance-optimizer | AP-083, AP-085 | 0.44.1 |
| AP-057 | PARTIAL | Priority Scheduler i Load Balancer | AP-031, AP-033 | 0.44.5 |
| AP-058 | PARTIAL | Quota Manager i budżet globalny | AP-031 | 0.44.5 |
| AP-059 | PARTIAL | Global Dashboard i Application Dashboard | AP-029, AP-031 | 0.44.5 |
| AP-092 | PARTIAL | Skill: parallel-task-manager | AP-031, AP-033, AP-035, AP-077 | 0.44.3 |

### 06. Integracje aplikacyjne i zgodność kontraktów

1. Uzgodnić lokalne kontrakty aplikacji oraz deklarowane możliwości z rzeczywistą dokumentacją i testami.
2. Sprawdzić ręczny format Androida #341, kontrolę zakresu #334 i instrukcje WebSocket #343/#354.
3. Opracować testy zgodności Android/mObywatel, Linux, WebUI i Work/Julia na fixture; jawnie oddzielić model od dostępnego hosta.
4. Nie nawiązywać połączeń z nieznanymi urządzeniami, nie rozszerzać uprawnień ani nie włączać zdalnego sterowania z samej deklaracji.
5. Weryfikować integracje Replit i Context7 tylko w zakresie dostępnych projektów i dokumentacji; nie tworzyć nowego projektu bez potrzeby.

**Kryterium odbioru:** Zgodność schematu i testy odrzucenia nieautoryzowanych danych; realny host, jawna zgoda i wynik wymagane dla akceptacji.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-026 | READY | Uzgodnienie rozbieżnej gałęzi 0.40 z najnowszym 0.39 | AP-025 | 0.44.0 |
| AP-027 | PARTIAL | Audyt biblioteki skills i dynamiczne odkrywanie | AP-026 | 0.44.0 |
| AP-028 | READY | ADR infrastruktury i wspólny protokół aplikacji | AP-026 | 0.44.0 |
| AP-029 | READY | Application Registry i Capability Discovery | AP-028 | 0.44.0 |
| AP-036 | READY | Wspólny gateway REST/MCP i autoryzowany relay | AP-029, AP-031 | 0.44.2 |
| AP-037 | READY | Linux Bridge: Gateway, SSH, CLI, systemd | AP-036 | 0.44.2 |
| AP-038 | READY | WebSocket i zdarzenia aplikacji | AP-036 | 0.44.2 |
| AP-039 | READY | WebUI Bridge | AP-036 | 0.44.2 |
| AP-040 | READY | GUI/TUI Bridge | AP-036 | 0.44.2 |
| AP-041 | READY | Adaptery pierwszych aplikacji Linux | AP-036 | 0.44.2 |
| AP-042 | READY | Audyt, protokół i bezpieczeństwo Super Apki | AP-029 | 0.44.3 |
| AP-043 | READY | Transport, Binder i trwała kolejka Android | AP-042, AP-036 | 0.44.3 |
| AP-044 | READY | Sterowanie dozwolonymi aplikacjami i panel Bridge | AP-043 | 0.44.3 |
| AP-045 | READY | Pliki i Artifact Transfer Android | AP-043, AP-002 | 0.44.3 |
| AP-046 | READY | Dwukierunkowy kontrakt AutoPilot–Super Apka | AP-043, AP-036 | 0.44.3 |
| AP-047 | READY | Testy bezpieczeństwa i pilotaż urządzenia | AP-044, AP-045, AP-046 | 0.44.3 |
| AP-048 | PARTIAL | Julia Bridge: rzeczywisty kanał i kontrakt | AP-030, AP-036 | 0.44.4 |
| AP-049 | PARTIAL | Adapter Julia i Event Bus | AP-048 | 0.44.4 |
| AP-050 | PARTIAL | Work/Codex: delegowanie i bezpieczny fallback | AP-048 | 0.44.4 |
| AP-069 | READY | Autoryzowany klient AutoPilot–mObywatel | AP-036, AP-043, AP-046 | 0.44.3 |
| AP-070 | READY | Wbudowana przeglądarka Via-style w Super Apce | AP-042, AP-069 | 0.44.3 |
| AP-071 | READY | Ograniczone capabilities przeglądarki i transfer | AP-069, AP-070, AP-045 | 0.44.3 |
| AP-072 | READY | Pilotaż E2E i dwustronny rejestr integracji | AP-069, AP-070, AP-071, AP-047 | 0.44.3 |
| AP-089 | PARTIAL | Skill: application-bridge | AP-036, AP-046, AP-069, AP-074 | 0.44.3 |
| AP-090 | PARTIAL | Skill: browser-operator | AP-039, AP-070, AP-071, AP-089 | 0.44.3 |
| AP-091 | PARTIAL | Skill: plugin-composer | AP-074, AP-089 | 0.44.3 |
| AP-155 | READY | Integracja unikalnego Application Registry i ledger | AP-141 | 0.44.2 |
| AP-156 | READY | Transport WSS i autoryzowany relay | AP-155 | 0.44.2 |
| AP-157 | READY | Adaptery aplikacji Linux/WebUI/GUI/TUI | AP-155 | 0.44.2 |
| AP-158 | READY | Pilotaż mObywatel/Super Apka i transport Android | AP-155 | 0.44.3 |
| AP-159 | READY | Rzeczywisty kanał Julia–AutoPilot–Work/Codex | AP-155 | 0.44.4 |

### 07. Runtime lokalny i sprzęt

1. Ustalić rzeczywiste wąskie gardło przed wyborem języka lub sprzętu.
2. Zachować Python jako bazę porównawczą; testować Rust/C++/Go, SIMD/ASM i WASM wyłącznie w lokalnych, ograniczonych eksperymentach po pomiarze.
3. Sprawdzić kompatybilność ABI, architektury ARM/x86, licencje, reprodukowalność i testy równoważności.
4. Zweryfikować rzeczywiście dostępne ONNX CPU/GPU/NPU i koszty energii; nie wnioskować o ChatGPT z lokalnego mikrobenchmarku.
5. Przy braku przewagi zachować dotychczasowe rozwiązanie.

**Kryterium odbioru:** Porównywalne wyniki, licencje, kompatybilność, mierzalna przewaga i brak regresji; brak hosta oznacza NOT_RUN.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-051 | READY | Audyt hosta, HardwareDetector i minimalny WebRuntime | AP-028 | 0.44.5 |
| AP-052 | READY | ModelManager i audyt modeli ONNX | AP-051 | 0.44.5 |
| AP-053 | READY | AndroidRuntime w Super Apce i benchmark tabletu | AP-052, AP-046 | 0.44.5 |
| AP-054 | READY | AdaptiveScheduler, ThermalManager i RuntimeFallback | AP-053 | 0.44.5 |
| AP-055 | READY | Local AI Bridge i integracja modeli | AP-053 | 0.44.5 |
| AP-056 | READY | Bezpieczeństwo EDGE-40 i decyzja per provider | AP-053 | 0.44.5 |
| AP-093 | PARTIAL | Skill: onnx-runtime-manager | AP-051, AP-052, AP-053, AP-056, AP-089 | 0.44.5 |
| AP-106 | PARTIAL | ADR architektury hybrydowej Python/Rust/C/C++ | AP-097, AP-099 | 0.45.2 |
| AP-107 | PARTIAL | Wersjonowany kontrakt Native Core | AP-106 | 0.45.2 |
| AP-108 | PARTIAL | Rust — prototyp rdzenia obliczeniowego | AP-107 | 0.45.2 |
| AP-109 | PARTIAL | Adapter Python i automatyczny fallback | AP-108 | 0.45.2 |
| AP-110 | PARTIAL | C/C++ i Go — ocena wyspecjalizowanych komponentów | AP-106, AP-107 | 0.45.2 |
| AP-111 | PARTIAL | Reprodukowalna kompilacja, pakiety i bezpieczeństwo ABI | AP-109 | 0.45.2 |
| AP-112 | PARTIAL | Profiler CPU i Hardware Capability Matrix | AP-097, AP-106 | 0.45.3 |
| AP-113 | PARTIAL | SIMD AVX2/NEON i bezpieczne wykrywanie w runtime | AP-112, AP-108 | 0.45.3 |
| AP-114 | PARTIAL | ASM x86-64/AArch64 — mikrojądra warunkowe | AP-113, AP-099 | 0.45.3 |
| AP-115 | PARTIAL | Przyspieszone parsowanie i kompresja | AP-109, AP-113 | 0.45.3 |
| AP-116 | PARTIAL | Natywne przetwarzanie audio i SIMD | AP-110, AP-113 | 0.45.3 |
| AP-117 | PARTIAL | WASM / WASM SIMD — przenośny rdzeń | AP-107, AP-108 | 0.45.3 |
| AP-118 | PARTIAL | ONNX Runtime i profile CPU/GPU/NPU | AP-112, AP-106 | 0.46.0 |
| AP-119 | PROPOSED | GPU compute — Vulkan/CUDA/WebGPU warunkowo | AP-118 | 0.46.0 |
| AP-120 | PROPOSED | NPU / Android ARM — QNN/NNAPI lub obsługiwany backend | AP-118 | 0.46.0 |
| AP-121 | PROPOSED | Adaptive Runtime Selector | AP-109, AP-112, AP-118 | 0.46.1 |
| AP-122 | PARTIAL | Mobile Benchmark i Thermal/Energy Manager | AP-121 | 0.46.1 |
| AP-123 | PROPOSED | Hybrid Engine — integracyjna bramka wydajności | AP-099, AP-104, AP-121, AP-122 | 0.46.1 |
| AP-162 | READY | Pełny FFI i pakiety wieloplatformowe | AP-142, AP-161 | 0.45.2 |
| AP-163 | READY | Domknięcie SIMD/ASM/PGO, ZIP, audio i WASM | AP-162 | 0.45.3 |
| AP-164 | READY | Rzeczywiste ONNX CPU/GPU/NPU i fallback | AP-162 | 0.46.0 |
| AP-165 | READY | Runtime adaptacyjny, energia i E2E benchmark | AP-161, AP-163, AP-164 | 0.46.1 |

### 08. Profile specjalistyczne i przenośność

1. Zachować i ocenić profile programowania, kursów, multimediów, nauki i kontroli źródeł.
2. Zdefiniować zadania referencyjne na własnych repozytoriach, w tym Moodle; mierzyć jakość i kompletność wyniku.
3. Porównać propozycje zmian instrukcji A/B i dokumentować rollback; zmiany procedur wymagają przeglądu.
4. Weryfikować adaptery repozytoriów na dokumentacji i danych testowych; GitLab pozostaje opcjonalny.
5. Nie rozwijać kolejnego profilu, jeśli istniejący spełnia te same kryteria.

**Kryterium odbioru:** Wynik referencyjny, źródła, licencje, testy regresji i jawne ograniczenia; bez automatycznej zmiany własnych uprawnień.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-060 | PROPOSED | moodle-course-orchestrator i course-continuity-manager | — | 0.47.1 |
| AP-061 | PROPOSED | academic-chapter-writer i scientific-source-verifier | — | 0.47.1 |
| AP-062 | PROPOSED | medical-content-reviewer i theological-content-reviewer | — | 0.47.1 |
| AP-063 | PROPOSED | educational-media-builder i Application Artifact Bridge | AP-002, AP-036 | 0.47.1 |
| AP-064 | PROPOSED | gift-exam-generator i moodle-package-validator | — | 0.47.1 |
| AP-065 | PROPOSED | course-quality-auditor | — | 0.47.1 |
| AP-094 | PARTIAL | Skill: multimedia-production | AP-002, AP-063, AP-091 | 0.47.1 |
| AP-095 | PARTIAL | Skill: course-production-engine | AP-060, AP-061, AP-064, AP-065, AP-078 | 0.47.1 |
| AP-096 | PARTIAL | Skill: knowledge-research-engine | AP-061, AP-074, AP-079 | 0.47.1 |
| AP-124 | PROPOSED | Rejestr propozycji usprawnień procedur | AP-097 | 0.47.0 |
| AP-125 | PROPOSED | Eksperymenty A/B procedur i selekcja strategii | AP-124, AP-099 | 0.47.0 |
| AP-126 | PROPOSED | Kontrolowana promocja i rollback procedur | AP-125 | 0.47.0 |
| AP-127 | PROPOSED | Profile programowania i naprawy kodu | AP-104 | 0.47.1 |
| AP-128 | PROPOSED | Profile edukacji i produkcji kursów | AP-127 | 0.47.1 |
| AP-129 | PROPOSED | Macierz jakości i regresji profili | AP-128, AP-126 | 0.47.1 |
| AP-130 | PROPOSED | Kontrakt przenośnych adapterów repozytoriów | AP-107 | 0.48.0 |
| AP-131 | PROPOSED | Opcjonalny adapter GitLab i inne dostępne transporty | AP-130 | 0.48.0 |
| AP-166 | READY | Wyspecjalizowana produkcja kursów i jakość profili | AP-149 | 0.47.1 |

### 09. Artefakty, narracja i audio

1. Sprawdzić transfer rzeczywistych artefaktów w dostępnych narzędziach; rozliczyć ZIP, rozmiary, hash i odczyt.
2. Uzgodnić BrowserAct/Read Aloud/Piper wyłącznie w zakresie faktycznych możliwości hosta.
3. Porównać parametry FFmpeg/SoXR i jakość audio na jawnych próbkach.
4. BWE oceniać na dostępnych modelach, porównywalnych sygnałach i licencjach, nie tylko syntetycznych testach.
5. Zachować formaty i legalny dostęp; nie omijać ograniczeń usług.

**Kryterium odbioru:** Rzeczywiste artefakty i odczyt, pomiary jakości, poprawność danych; niedostępne integracje jawnie NOT_RUN.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-002 | PARTIAL | Rzeczywisty transfer plików z generatorów | AP-001 | 0.43.8 |
| AP-018 | PARTIAL | Eksport Read Aloud Chrome/Brave/Work | AP-016 | 0.43.9 |
| AP-019 | PARTIAL | BrowserAct Cloud v3 | AP-016 | 0.43.9 |
| AP-020 | PARTIAL | Piper PL i konwersja SoXR VHQ | AP-016 | 0.43.9 |
| AP-021 | PARTIAL | HiFi-GAN BWE ONNX i jakość pasma | — | 0.43.9 |
| AP-022 | PARTIAL | Providery, bezpieczeństwo i fallback BWE | — | 0.43.9 |
| AP-024 | PARTIAL | Transport dużych artefaktów | AP-002 | 0.43.8 |
| AP-149 | READY | Transfer artefaktów rzeczywistych dostawców | — | 0.43.8 |
| AP-151 | READY | Rzeczywiste audio Read Aloud/BrowserAct/Piper | AP-149 | 0.43.9 |
| AP-152 | READY | Ocena BWE na rzeczywistych modelach i sygnałach | AP-151 | 0.43.9 |

### 10. Stabilizacja i wydanie

1. Rozliczyć pierwotne blokady AP-016/AP-025 bez downgrade ani obniżenia kryteriów.
2. Uzgodnić macierz testową E2E, pilotaże, migrację i rollback; potwierdzić różnice między kodem, pakietem i hostem.
3. Wykonać pełne testy kandydata, sprawdzić bezpieczeństwo, licencje, dane i zgodność manifestów.
4. Przygotować kandydat 1.0.0-rc.1 dopiero po wymaganych dowodach; wersja stabilna po formalnej akceptacji.
5. Publiczny katalog pozostaje osobną warunkową decyzją AP-017.

**Kryterium odbioru:** Dokładny SHA i drzewo, wszystkie wymagane dowody, niezależny odczyt pakietu i jawna autoryzacja dystrybucji.

| ID | Dotychczasowy stan | Zadanie | Zależności | Dotychczasowy cel |
|---|---|---|---|---|
| AP-016 | BLOCKED | Scalenie, stabilny pakiet i prywatne wydanie 0.39.5 | AP-002, AP-015, AP-003 | 0.43.8 |
| AP-017 | CONDITIONAL | Katalog publiczny — oddzielna decyzja | — | 1.0.0 |
| AP-025 | BLOCKED | E2E, A/B i decyzja o stabilności | AP-016, AP-018, AP-019, AP-020, AP-021, AP-022, AP-023, AP-024 | 0.43.10 |
| AP-066 | READY | Testy rozproszonego Control Center | AP-047, AP-033, AP-035, AP-041, AP-049, AP-050, AP-056, AP-059 | 0.44.6 |
| AP-067 | READY | Pilotaż rzeczywistych sesji 3, następnie 6+ | AP-066 | 0.44.6 |
| AP-068 | READY | Migracja, rollback i wydanie 0.40 | AP-066, AP-067 | 0.44.6 |
| AP-132 | PROPOSED | Macierz E2E i przygotowanie 1.0.0-rc.1 | AP-123, AP-126, AP-129, AP-130 | 1.0.0-rc.1 |
| AP-153 | READY | Bramka domknięcia historycznej stabilizacji | AP-148, AP-150, AP-152 | 0.43.10 |
| AP-160 | READY | Rozproszony Control Center — integracja i pilotaż | AP-158, AP-159 | 0.44.6 |
| AP-167 | READY | Kandydat 1.0: pełna akceptacja i rollback | AP-153, AP-160, AP-165, AP-166 | 1.0.0-rc.1 |
| AP-168 | READY | Stabilne wydanie 1.0.0 i odrębna dystrybucja | AP-167 | 1.0.0 |

## Zasady aktualizacji planu

Każdy wynik odnosić do istniejącego AP i aktualnego źródła. Nie zaliczać tej propozycji jako ukończenia pakietu. Przy aktualizacji kanonicznego rejestru zachować pełne oryginalne kryteria i dowody; nie zamieniać statusów masowo. Publikacja prywatna i publiczna oraz zmiany harmonogramów pozostają osobno autoryzowane.

Weryfikacja przypisania: 183 różne identyfikatory, zero braków, zero duplikatów. Wersje docelowe pozostają historycznie zachowane w JSON; ewentualna renumeracja wymaga osobnego uzgodnienia.
