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
| 0.40.0 | Audyt biblioteki umiejętności, koordynator wieloinstancyjny i EDGE-40 | Qwen, Agnix, ONNX Runtime |
| 0.41.0 | Kontrolowane uczenie się procedur | AgentSys, Qwen |
| 0.42.0 | Profile programistyczne i edukacyjne | Superpowers, Spec Kit |
| 0.43.0 | Przenośność integracji, opcjonalny GitLab | Codex, AgentSys |
| 0.44.0 | Wydajność długich sesji, pomiary Chat/Work i raport mobilny | Aider, Mini-SWE-Agent |
| 1.0.0-rc.1 | Testy integracyjne, licencje i A/B | Wszystkie |
| 1.0.0 | Wydanie stabilne | Audyt końcowy |

Źródła to kandydaci do analizy, nie lista skopiowanych komponentów. Przed importem kodu zweryfikuj konkretny SHA, licencję pliku, zależności i wymagane oznaczenia; zapisz pochodzenie. Nie uruchamiaj kodu zewnętrznego bez autoryzacji. Brak własnego wykonawcy nie jest podstawą do deklarowania funkcji systemowych jako działających w ChatGPT.

## Kolejka uzupełniająca 0.39.x–0.40.x
[DEVELOPMENT_BACKLOG.md](DEVELOPMENT_BACKLOG.md) zawiera zaległości wcześniejszych linii, rozwój współbieżności, Julia Bridge i zachowany zakres EDGE-40. Stosuj tę kolejkę w kolejnych sesjach; nie zmienia ona autoryzacji ani istniejących bramek wydania.

## 0.40.0 — EDGE-40: audyt ONNX Edge Runtime na Androidzie

**Status: PLAN / READY do realizacji audytu; brak potwierdzonej inferencji na tablecie.** Rozszerzenie istniejącego audytu biblioteki umiejętności, nie jego zastępstwo. Celem jest ustalenie, czy i w jakim zakresie AutoPilot może korzystać z lokalnych CPU, GPU i NPU urządzenia, szczególnie w aplikacji ChatGPT na Androidzie. Skill sam nie uruchamia JavaScript, WASM, natywnych bibliotek ani modelu. Najpierw należy potwierdzić dostępność rzeczywistego interfejsu wykonawczego i dozwolonego kanału zwrotnego.

| ID | Zadanie audytowe | Kryterium akceptacji |
|---|---|---|
| EDGE-40-01 | Audyt hosta i pakietu wtyczki | Rozróżnienie skill, interfejsu Apps SDK/MCP, Chat, Work, przeglądarki i natywnego Androida; potwierdzona możliwość osadzenia komponentu lub jawny BLOCKED. |
| EDGE-40-02 | HardwareDetector i bezpieczna diagnostyka | Sprawdzenie WebAssembly, SIMD, wątków, crossOriginIsolated, WebGPU (adapter i urządzenie), WebNN (kontekst i urządzenie, jeśli dostępne), wersji runtime oraz ograniczeń CSP, sandbox i pamięci. Brak API nie oznacza braku sprzętu. Bez trwałego fingerprintingu. |
| EDGE-40-03 | Minimalny WebRuntime | Przypięta wersja ONNX Runtime Web, mały model testowy z ustalonym wejściem/oczekiwanym wyjściem, rzeczywiste wykonanie WASM, WebGPU i ewentualnie WebNN osobno; raport rzeczywistego providera, błędów i tolerancji numerycznej. Cicha degradacja do CPU nie jest dowodem GPU/NPU. |
| EDGE-40-04 | ModelManager i rejestr modeli | Manifest źródła, licencji, rewizji, SHA-256, rozmiaru, opsetu, tensorów, kwantyzacji, zależności/tokenizera, zgodności providerów; pobieranie na żądanie, ograniczony cache, usuwanie i kontrola integralności. Bez dodawania dużych wag do pakietu. |
| EDGE-40-05 | Audyt kandydatów ONNX | Jina Code, BGE-M3, BGE Reranker, MiniLM, Qwen/Qwen Coder, Florence-2; Piper PL, HiFi-GAN BWE, NovaSR, LavaSR, DeepFilterNet, Whisper, Silero VAD. Sprawdzić dostępność faktycznych eksportów, licencje, operatory i wymagania RAM; nie zakładać zgodności każdej odmiany. Priorytet: mały model testowy, VAD/audio, lekkie embeddingi, następnie reranker i LLM. |
| EDGE-40-06 | BenchmarkEngine na rzeczywistym tablecie | Powtarzalne porównanie CPU/WASM, WebGPU oraz WebNN, jeśli dostępne: inicjalizacja, warm-up, p50/p95 latencji, przepustowość, RAM/energia/temperatura tylko przy dostępnym pomiarze, poprawność wyjścia, awarie i throttling. Nieobserwowalne wartości null. Porównanie z samodzielną przeglądarką; nie utożsamiać jej wyników z aplikacją ChatGPT. |
| EDGE-40-07 | AndroidRuntime — wariant alternatywny | Projekt opcjonalnej APK z ONNX Runtime, CPU ARM/NEON/XNNPACK, QNN na zgodnym sprzęcie oraz właściwymi dostępnymi providerami GPU/NPU; NNAPI wyłącznie warunkowo (przestarzałe od Androida 15). Ustalić rzeczywiste API komunikacji z wtyczką, autoryzację, prywatność, ograniczenia Androida i cyklu życia. Nie tworzyć ani instalować APK bez zgody. |
| EDGE-40-08 | AdaptiveScheduler / ThermalManager / RuntimeFallback | Dobór na podstawie zweryfikowanej zgodności, wyników, limitów RAM i energii; ograniczenia rozmiaru, kolejka, anulowanie, obsługa błędów, kontrolowane przejście na CPU albo zatwierdzony serwer. Nie preferować NPU bez pomiarów. Brak czujników oznaczać UNKNOWN. |
| EDGE-40-09 | Integracja z AutoPilot | Ocenić semantyczne wyszukiwanie kodu, selekcję kontekstu, pamięć projektową według SHA, klasyfikację CI, narrację i audio; kontrakt żądanie/wynik z identyfikatorem, rzeczywistym providerem i dowodami. Wynik modelu nie nadaje uprawnień, nie zastępuje testów i nie może sam autoryzować zapisów. Brak automatycznej komunikacji oznaczyć BLOCKED. |
| EDGE-40-10 | Bezpieczeństwo, testy i decyzja wydawnicza | Testy błędów, braku GPU/NPU, fallbacku, uszkodzonych modeli, anulowania, limitów i izolacji danych; brak sekretów i prywatnego kodu w telemetrii. Porównać koszt i jakość z dotychczasową metodą. Raport GO / PARTIAL / NO-GO per host i provider z dowodami. |

### Kolejność i bramki

- 01 → 02 → 03 → 06: najpierw rzeczywista możliwość wykonania, potem wydajność. 04 i 05 można przygotować niezależnie; 07 tylko jako wariant, jeśli host nie udostępnia odpowiedniego runtime. 08–10 zależą od potwierdzonych wyników i jawnego zakresu.
- Pierwszy prototyp powinien używać wyłącznie syntetycznych danych i małego modelu, bez prywatnych repozytoriów. Testy CI/symulacje nie są dowodem wykonania na tablecie.
- Dowód testu na urządzeniu: środowisko (ChatGPT Android lub przeglądarka/APK), wersje aplikacji/runtime, model i hash, żądany oraz rzeczywiście użyty provider, wynik inferencji, pomiary, czas i status. Nie deklarować użycia NPU na podstawie obecności WebNN lub nazwy urządzenia.
- Brak obietnicy działania po zamknięciu interfejsu, zwiększenia limitów ChatGPT, wykonywania lokalnych modeli w harmonogramach chmurowych albo dostępności lokalnego serwera z hosta. Zewnętrzny serwer, transmisja danych, instalacja, publikacja i nowe uprawnienia wymagają odrębnej autoryzacji.
- Zachować obecne zasady AutoPilot: GitHub-first, checkpointy, weryfikacja SHA, rozdzielenie odczytu i zapisu oraz niezależne bramki CI/PR/wydania. Audyt ma przygotować decyzję architektoniczną, nie wymuszać implementacji wszystkich modeli w 0.40.0.

