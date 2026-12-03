# Uzgodnienie zakresu 0.39.5.x — LEGACY + AI Development Center V2

Ten plan zastępuje kolejność publikacji z docs/roadmap-0.39.5.x.md na rozbieżnych gałęziach V2. Zachowuje obie linie, nie przepisuje historii i nie nadaje uprawnień do scalania.

## Obserwacje 2026-12-03
- Legacy: d54a11fce56f241b147dfa3721c706854d91e978, 97 commitów ponad main, CI 47196485488 i 47196216201 success. Źródłowy manifest 0.39.5, opublikowana wersja prywatna nadal 0.39.4.
- Kandydat V2 0.39.5-1: bece905e3b89618f7b865cd38fb6318d3ba5aab4; względem legacy diverged, 40 ahead/97 behind. Wspólny przodek c547609e2a99533054c1ea830cf913223aec49fa.
- V2 0.39.5-2: bca95f26e9d22bf15bf39f4d1c949d8e632c7560. Gałąź 0.39.5-3-budget-portfolio założona, nie stanowi ukończonego modułu.
- Historyczny rejestr: 337/375 powiązań implementacyjnych, 38 braków H1–H5; 447/447 scenariuszy rzeczywistego hosta NOT_RUN. Zielone CI nie zastępuje testów hosta.

## Kolejność wydawnicza (skorygowana)
| Etap | Zakres |
|---|---|
| 0.39.5.1 / 0.39.5-1 | Zachować pełny legacy HEAD jako podstawę, uzgodnić LEG-01..24, R39-04..07 i rejestr dowodów; zsynchronizować metadane wersji, testy pakietu i dokumentację bez obniżania wymagań. Prywatne prerelease tylko po pełnym CI i bramkach; testy hosta pozostają jawnie otwarte. |
| 0.39.5.2 / 0.39.5-2 | Włączyć przyrostowo rdzeń V2 i adaptery Julia Gateway/Work na bazie legacy; przegląd nakładających się zmian, zachować testy i sprawdzić różnice sygnatur. |
| 0.39.5.3 / 0.39.5-3 | Priorytety portfela, budżet, integracja istniejących selektorów i deadline; nie duplikować starszych mechanizmów. |
| 0.39.5.4 / 0.39.5-4 | Watchdog i diagnostyka, zgodność z legacy recovery i harmonogramami. |
| 0.39.5.5 / 0.39.5-5 | Raporty Julii z dowodami, VERBOSE/DEBUG, Android i pomiary. |
| 0.39.5.6 / 0.39.5-6 | Testy integracyjne, regresje historyczne, H1–H5 i pozostałe dostępne scenariusze rzeczywistego hosta, kontrola pakietu. |
| 0.39.5 | Stabilizacja po rozliczeniu wymaganych kryteriów; nie deklarować ukończenia nieprzeprowadzonych testów. |

Pełny rozproszony koordynator i EDGE-40 pozostają odrębnymi celami 0.40, o ile użytkownik nie zmieni zakresu. Lokalna implementacja referencyjna nie potwierdza natywnego transportu Julia/Work.

## Bramki
Nie publikować wcześniejszych rozbieżnych kandydatów V2 jako kolejnego wydania. Nie usuwać gałęzi ani nie nadpisywać wersji stabilnej. Przenosić funkcjonalności na bazę legacy w małych logicznych commitach, z porównaniem plików i świeżym pełnym CI. Po każdym gotowym etapie kontrola Plugin Creator, zgodność obu manifestów i źródła pakietu, expected_release_id, odczyt nowego wydania. Weryfikacja rzeczywistego hosta osobno. Cel do 30 zadań i 45 minut w autoryzowanym przebiegu, nie liczba commitów. 
