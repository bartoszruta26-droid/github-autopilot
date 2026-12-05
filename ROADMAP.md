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
