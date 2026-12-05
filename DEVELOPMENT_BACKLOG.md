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
