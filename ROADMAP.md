# Obowiązująca kolejność przyszłych wersji — ROADMAP-RECOVERY-20261205

Decyzja właściciela z 2026-12-05: po audycie odzyskać pominięte i niedokończone funkcje, następnie rozwijać projekt według nowej numeracji. Baza audytu: `33e88547aed5be5ee0fa59e4b0801155813b98e6`, tree `5650d31ff153de2c002dc8f961e3f71c144e1f3f`, wersja źródłowa 0.43.3-1. Zachowano wszystkie AP-001–132 i dodano AP-133–168 (36 nowych pakietów integracyjnych/naprawczych); razem 168 w historycznej rewizji, w tym AP-001 historycznie DONE. Stan nie jest dowodem ukończenia funkcji. Nowe wersje są celami przyszłymi; nie zmieniają tagów, manifestów ani opublikowanych wersji. Kanoniczna kolejka: [UNIFIED_ROADMAP_039_040.json](docs/development/UNIFIED_ROADMAP_039_040.json). Historyczne przypisania zachowane w `previousGroups` i `originalVersion`; oryginalne kryteria, zależności, statusy i aliasy pozostają w JSON. W razie kolizji z historyczną tabelą niżej stosować nowy target i pierwotne bramki. Nie wznawiać zakończonych prac bez dowodu regresji.

**P0 CROSS-CHAT-ACCEPTANCE-V1 (2026-12-07):** najważniejszy cel rozwoju to sprawne działanie tej samej wtyczki w innych czatach nad innymi repozytoriami. W bieżącej wersji pierwszeństwo mają rzeczywista przenośność startu, izolacja sesji, wznowienie i niezależna weryfikacja; zachowaj zależności i pierwotny deadline. [Macierz akceptacji hosta](docs/development/CROSS_CHAT_ACCEPTANCE_20261207.md). Zielone testy lokalne i CI nie stanowią dowodu działania w osobnym czacie.

**Aktualizacja LIVENESS-REPAIR-20261205:** dodano AP-169–183 (15 pakietów, łącznie 183) i cztery wersje 0.43.3-4–7 przed 0.43.4. [Plan naprawczy](docs/development/LIVENESS_REPAIR_20261205.md). Status READY nie oznacza wykonania.

**Uzupełnienie dokumentacji z 2026-12-10:** [priorytety rozwojowe](docs/development/ROADMAP_PRIORYTETY_20261210.md), [odzyskana historyczna macierz odbioru](docs/development/CROSS_CHAT_ACCEPTANCE_20261207.md), [audyt rozbieżności PR](docs/development/HISTORICAL_PR_RECONCILIATION_20261210.md) i [pomiary lokalne](docs/development/COHORT_SERIES_BENCHMARK_20261210.md) stanowią dokumentację uzupełniającą. Wszystkie dziesięć historycznych scenariuszy CC01–CC10 pozostaje NOT_RUN; zielone CI i zgodność pakietu nie zastępują dowodów odbioru w rzeczywistym środowisku. To uzupełnienie nie zmienia kanonicznych statusów, zależności, priorytetów ani uprawnień.

**Nakładka zamknięcia 0.43 (2026-12-14):** [30 ponumerowanych prac w trzech ciągach](docs/development/CLOSE_043_20261214.md) i [JSON](docs/development/CLOSE_043_20261214.json) grupują 60 AP bez zmiany kanonicznych statusów, kryteriów i zależności. Cel 0.43.10; brak wymaganej akceptacji hosta blokuje domknięcie.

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

Bramki: naprawy najpierw; zachować V2/V6, aktualny kanoniczny profil (domyślnie 45 min, do 480 s na commit, jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie), CYCLIC-PASS-5-V1 przy jawnym żądaniu powtarzania pięciu przebiegów, bez resetu terminu; wcześniejsze jawne limity i checkpointy pozostają w mocy (historyczne 32 min i 180 s); 40 odczytów CI, trzy próby, dokładny SHA, CAS, niezależną weryfikację i AGENTS.md. Zależności i zgody mają pierwszeństwo przed numerem wersji. Starsze bramki AP-016/025/068 uzgodnić na aktualnej wersji bez downgrade; brak dowodów = BLOCKED, nie fikcyjne DONE. Niezależne prace tylko w dozwolonej izolacji. Publikacja, merge main, zmiana harmonogramów i aktywacja zewnętrznego wykonawcy wymagają właściwej autoryzacji. AP-017 i opcjonalny GitLab pozostają warunkowe.

W chwili odczytu lista otwartych PR zawierała 97 pozycji; pełny snapshot numerów, head SHA i ref znajduje się w `executionRevision.openPullRequests` JSON. To rejestr do uzgodnienia, nie lista zmian do automatycznego scalenia. Historyczna macierz E01–E447: 447 NOT_RUN; 38 braków H1–H5. Aktualizacja statusu wyłącznie na podstawie dowodów.

---

## Historyczna numeracja i kryteria — zachowane dla dowodów, nie aktualna kolejka

# Rozszerzony plan AutoPilot po 0.28.0

Praca sekwencyjna w Chat i Work, zależna od udostępnionych narzędzi. Preferuj bezpośrednie integracje oraz kontrolowane przekazanie koniecznych operacji w istniejącym Work. Każde wydanie: testy, odczyt commitów, CI i PR. Scalenie i publikacja wyłącznie po odrębnej autoryzacji. Nie ma gwarancji terminów ani autonomicznej pracy poza sesją.

| Wersja | Zakres | Inspiracja |
|---|---|---|
| 0.29.0 | Rejestr możliwości i dobór umiejętności | Qwen Code, Goose |
| 0.30.0 | Mapa repozytorium | Aider, Repomix |
| 0.31.0 | Selekcja i kompresja kontekstu | Aider, OpenHands |
| 0.32.0 | Wybór kolejnych zadań | AgentSys |
| 0.33.0 | PLAN, ARCHITECT, ACT, EDIT | Cline, Aider |
| 0.34.0 | Reguły projektowe i bramki operacji | Codex, Cline |
| 0.35.0 | Diagnostyka i naprawa testów | Aider, Qwen |
| 0.36.0 | Przegląd kodu i redukcja zbędnej treści | AgentSys, Qwen |
| 0.37.0 | Bramki wydawnicze | AgentSys Ship |
| 0.38.0 | Pamięć projektowa z dowodami, Chat/Work i hands-free handoff | Tacit, Qwen |
| 0.39.0 | Budżet czasu, zachowanie terminu i opcjonalny eksport narracji | Cline, LangGraph |
| 0.39.1 | Piper, import nagrań, przekazanie Browser/Work | FFmpeg, Piper |
| 0.39.2 | GitHub-first dla harmonogramów, VERBOSE 3 / DEBUG 3, BrowserAct transfer i odzyskiwanie | Własna implementacja, BrowserAct Cloud v3 |
| 0.39.3–0.39.x | Rzeczywisty eksport BrowserAct, MP3 320 kb/s CBR, SoXR VHQ, opcjonalne neuronowe rozszerzanie pasma i bramka wykonania harmonogramu V4 | FFmpeg, lokalne modele BWE (do oceny) |
| 0.40.0 | Audyt biblioteki umiejętności | Qwen, Agnix |
| 0.41.0 | Pomiary i profilowanie end-to-end | AP-097–AP-099 |
| 0.41.1 | Optymalizacja komunikacji i kontekstu | AP-100–AP-102 |
| 0.41.2 | Przyrostowa analiza i bezpieczna równoległość | AP-103–AP-105 |
| 0.42.0 | Rust Native Execution Core — projekt i prototyp | AP-106–AP-108 |
| 0.42.1 | Integracja natywna i wydania wieloplatformowe | AP-109–AP-111 |
| 0.43.0 | CPU, SIMD i selektywny ASM | AP-112–AP-114 |
| 0.43.1 | Dane binarne, dokumenty i audio | AP-115–AP-117 |
| 0.44.0 | GPU, NPU i lokalna inferencja | AP-118–AP-120 |
| 0.44.1 | Adaptacyjny wybór runtime i pomiar mobilny | AP-121–AP-123 |
| 0.45.0 | Kontrolowane uczenie się procedur — dawny zakres 0.41 | AP-124–AP-126 |
| 0.46.0 | Profile programistyczne i edukacyjne — dawny zakres 0.42 | AP-127–AP-129 |
| 0.47.0 | Przenośność integracji i opcjonalny GitLab — dawny zakres 0.43 | AP-130–AP-132 |
| 1.0.0-rc.1 | Testy integracyjne, licencje i A/B | Wszystkie |
| 1.0.0 | Wydanie stabilne | Audyt końcowy |

Źródła to kandydaci do analizy, nie lista skopiowanych komponentów. Przed importem kodu zweryfikuj konkretny SHA, licencję pliku, zależności i wymagane oznaczenia; zapisz pochodzenie. Nie uruchamiaj kodu zewnętrznego bez autoryzacji. Brak własnego wykonawcy nie jest podstawą do deklarowania funkcji systemowych jako działających w ChatGPT.

## Kolejka uzupełniająca 0.39.x–0.40.x
[DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md) zawiera zaległości wcześniejszych linii, rozwój współbieżności, Julia Bridge i zachowany zakres EDGE-40. Stosuj tę kolejkę w kolejnych sesjach; nie zmienia ona autoryzacji ani istniejących bramek wydania.

## 0.39.5 — domknięcie starszych funkcji
Obejmuje L-01..L-07 (linie 0.12–0.38) oraz R39-04..07. [Plan 24 zadań](docs/development/LEGACY_0395.md). Nie przesuwaj tych siedmiu grup do 0.40 bez decyzji użytkownika. Rozwój koordynatora 0.40 pozostaje odrębny.

## Plan po 0.40 — Hybrid Performance Engine
Zatwierdzona numeracja AP-097–AP-132: [szczegółowy rejestr](docs/development/UNIFIED_ROADMAP_039_040.md#rozszerzenie-zatwierdzone-2026-12-04--ap-097ap-132) i [JSON](docs/development/UNIFIED_ROADMAP_039_040.json). Zachować wszystkie AP-001–096, wcześniejsze wersje i dowody. 0.41 pomiary/komunikacja, 0.42 Rust i natywny rdzeń, 0.43 SIMD/ASM/WASM, 0.44 runtime i lokalna AI, 0.45 kontrolowane uczenie (dawne 0.41), 0.46 profile (dawne 0.42), 0.47 przenośność (dawne 0.43). Wydania 1.0 bez zmian. Najpierw mierzyć realną przepustowość; żadnej obietnicy natywnego wykonania w ChatGPT, obchodzenia limitów lub zwiększonego mnożnika bez pomiarów.


## 0.42.1 — priorytet P0: CI-WAIT-RESUME (decyzja 2026-12-05)

Uzupełnienie AP-084/AP-077/AP-087, bez zmiany numeracji AP-001–132. Po zapisie i odczycie commitu nie kończyć przebiegu wyłącznie dlatego, że wymagane CI pozostaje w kolejce lub trwa. W ramach tej samej autoryzowanej sesji przejść do WAIT_CI, zapisać checkpoint i ponawiać odczyt, a po rozstrzygnięciu wrócić do kolejki bez polecenia „kontynuuj”. Szczegółowe kryteria: DEVELOPMENT_BACKLOG.md, CI-WAIT-01–12. Po zakończeniu sesji wznowienie wymaga istniejącego, rzeczywiście dostępnego i autoryzowanego wykonawcy (np. harmonogramu lub zdarzenia workflow); sama instrukcja skill nie zapewnia timera ani pracy w tle. Stan: PLANNED.
