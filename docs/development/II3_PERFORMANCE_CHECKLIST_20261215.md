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


## Checkpoint rozszerzenia II-3 — 2026-12-15

Bazowy `main`: `14ae520ff84208b048086ce412d5353985d71107`. Implementacja (przed zapisaniem tego checkpointu): `00743ff63217293735144d9d4b66b1bb1e7e2938`. Commit testów: `8dfe18f75f57f6956072712ae5d4446b3c613666`.

Te punkty dokumentują **etapy działań**, nie dziesięć ukończonych zadań programistycznych. `x` oznacza wykonanie etapu w podanym wąskim zakresie, a nie zatwierdzenie całego przydziału.

1. [x] Potwierdzono main i AGENTS.md
2. [x] Potwierdzono pełny HEAD gałęzi i wspólną bazę main
3. [x] Sprawdzono rozdzielenie plików od innych PR
4. [x] Dodano testy zakresów CPU i rozrzutu wall-clock
5. [x] Dodano obliczanie min/max/spread CPU i wall-clock
6. [x] Zachowano syntetyczne oznaczenie źródła i brak atestacji hosta
7. [x] Odtworzono błąd brakujących pól na izolowanej logice
8. [x] Osiem ukierunkowanych asercji po zmianach przeszło na odtworzonej logice trzech modułów; nie pełny checkout
9. [ ] Uruchomić i zaliczyć pełną CI na ostatecznym SHA
10. [ ] Zakończyć niezależny przegląd i dopiero potem ocenić scalanie

**Ograniczenia:** brak uruchomienia niezależnych agentów, Replit nie wykazał dostępnej aplikacji, Context7 zgłosił limit. Nie wykonano kompletnego checkoutu repo w lokalnym środowisku z uwagi na brak dostępu sieciowego; lokalne asercje dotyczyły wyłącznie odtworzonej logiki. CI na nowych SHA pozostaje niepotwierdzone, więc nie scalać i nie wydawać. Historia zmian i checki są dostępne w PR #481.
