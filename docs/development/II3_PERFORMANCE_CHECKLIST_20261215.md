# II-3 — wydajność

Baza: `14ae520ff84208b048086ce412d5353985d71107` (`main` odczytany 2026-12-15). Gałąź: `ii3-performance-20261215`. Niniejsza lista to **plan**, nie wykonanie; status wszystkich zadań NOT_RUN. Zachowaj AGENTS.md i nie powielaj PR #478–#480. PR #478 obejmuje już optymalizacje context.py, benchmark.py oraz ci_diagnostics.py. Dopuszczone jedynie zakresy w obrębie tego repozytorium. Obowiązuje aktualny CI i niezależny przegląd przed scaleniem. Żadna czynność nie uruchamia zewnętrznych agentów ani wydania.

1. [ ] Zweryfikować baseline syntetyczny na dokładnym SHA. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
2. [ ] Sprawdzić wymagane zależności benchmarków. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
3. [ ] Oddzielić czas wall-clock od CPU. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
4. [ ] Wykryć rozgrzewkę pomiarową. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
5. [ ] Ustalić powtarzalność wejścia. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
6. [ ] Zebrać medianę oraz rozrzut. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
7. [ ] Oddzielić regresję od szumu. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
8. [ ] Sprawdzić brak zmiany semantyki. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
9. [ ] Porównać limity pamięci i czasu. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
10. [ ] Przygotować odrębny raport regresji. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
