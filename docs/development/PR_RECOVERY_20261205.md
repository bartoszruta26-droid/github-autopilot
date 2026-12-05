# AP-140 — audyt pozostałych historycznych PR (2026-12-05)

Main: `da893436893cba1077868fa944b475a77c54bb92`; wszystkie 18 kandydatów mają różnice bajtowe względem main. To nie dowód unikalności semantycznej. Nie scalać na podstawie starego CI.

| PR | Ścieżki diff | Zgodne blob/nieobecność | Różne | Historyczne CI |
|---|---:|---:|---:|---|
| #149 | 23 | 0 | 23 | NO_RUN |
| #134 | 5 | 0 | 5 | SUCCESS |
| #130 | 8 | 0 | 8 | SUCCESS |
| #124 | 32 | 0 | 32 | SUCCESS |
| #112 | 3 | 1 | 2 | SUCCESS |
| #111 | 4 | 3 | 1 | SUCCESS |
| #110 | 3 | 0 | 3 | SUCCESS |
| #109 | 5 | 2 | 3 | SUCCESS |
| #108 | 3 | 1 | 2 | SUCCESS |
| #107 | 5 | 3 | 2 | SUCCESS |
| #106 | 4 | 1 | 3 | SUCCESS |
| #105 | 5 | 0 | 5 | SUCCESS |
| #99 | 3 | 0 | 3 | SUCCESS |
| #95 | 3 | 0 | 3 | SUCCESS |
| #86 | 9 | 2 | 7 | SUCCESS |
| #68 | 10 | 0 | 10 | SUCCESS |
| #40 | 14 | 6 | 8 | FAILURE_INFRA_TIMEOUT |
| #39 | 8 | 1 | 7 | SUCCESS |

Kolejność: #124/#130/#134 — odzyskanie aplikacji z trójstronną kontrolą; #149 i natywne #105–112/#99/#95/#86 — deduplikacja względem obecnego drzewa; #68/#39/#40 — odzyskanie unikalnych poprawek bez cofania wydanej wtyczki. #40: log run 47202714183/job 144598469532 potwierdza timeout instalacji FFmpeg po 4 min, nie błąd testu kodu. Szczegóły SHA, baz i CI: `PR_RECOVERY_20261205.json`. AP-140 pozostaje częściowy do zakończenia przeglądu wszystkich gałęzi i semantycznych diffów. Nie zamknięto ani nie scalono PR.
