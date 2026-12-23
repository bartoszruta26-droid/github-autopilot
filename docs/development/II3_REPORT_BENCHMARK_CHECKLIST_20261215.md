# II-3 — raportowanie i benchmarki

Baza: `14ae520ff84208b048086ce412d5353985d71107` (`main` odczytany 2026-12-15). Gałąź: `ii3-report-benchmark-20261215`. Niniejsza lista to **plan**, nie wykonanie; status wszystkich zadań NOT_RUN. Zachowaj AGENTS.md i nie powielaj PR #478–#480. PR #478 obejmuje już optymalizacje context.py, benchmark.py oraz ci_diagnostics.py. Dopuszczone jedynie zakresy w obrębie tego repozytorium. Obowiązuje aktualny CI i niezależny przegląd przed scaleniem. Żadna czynność nie uruchamia zewnętrznych agentów ani wydania.

1. [ ] Zweryfikować pochodzenie próbek. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
2. [ ] Oddzielić pomiary hosta od syntetycznych. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
3. [ ] Zachować SHA i wersję w każdym raporcie. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
4. [ ] Zbadać niekompletne obserwacje czasu. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
5. [ ] Zbadać nakładające się interwały. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
6. [ ] Przetestować zerowy czas nakładania. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
7. [ ] Zagwarantować stabilne formatowanie. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
8. [ ] Zebrać powtarzalne próbki wejścia. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
9. [ ] Porównać wyniki dwóch przebiegów. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
10. [ ] Przygotować raport gotowości do wydania. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).


## Checkpoint rozszerzenia II-3 — 2026-12-15

Bazowy `main`: `14ae520ff84208b048086ce412d5353985d71107`. Implementacja (przed zapisaniem tego checkpointu): `9d77ca9ff78f8cc469577949184c5a4dc117aacf`. Commit testów: `39422a17e7c86f63f32dde11eef2700198ff779e`.

Te punkty dokumentują **etapy działań**, nie dziesięć ukończonych zadań programistycznych. `x` oznacza wykonanie etapu w podanym wąskim zakresie, a nie zatwierdzenie całego przydziału.

1. [x] Potwierdzono bazowy main i AGENTS.md
2. [x] Zweryfikowano HEAD i merge-base
3. [x] Zweryfikowano odrębne ścieżki PR
4. [x] Dodano testy liczników zdarzeń
5. [x] Odrzucano liczniki bool i niecałkowite
6. [x] Odrzucano aktywną liczbę interwałów większą niż obserwowane
7. [x] Zachowano prawidłowe nakładanie się dwóch obserwowanych interwałów
8. [x] Odtworzono przyjęcie nieprawidłowego licznika w izolowanej poprzedniej logice i zielone asercje po zmianie
9. [ ] Zaliczyć dokładne najnowsze testy CI
10. [ ] Przejść niezależny przegląd przed jakimkolwiek scaleniem

**Ograniczenia:** brak uruchomienia niezależnych agentów, Replit nie wykazał dostępnej aplikacji, Context7 zgłosił limit. Nie wykonano kompletnego checkoutu repo w lokalnym środowisku z uwagi na brak dostępu sieciowego; lokalne asercje dotyczyły wyłącznie odtworzonej logiki. CI na nowych SHA pozostaje niepotwierdzone, więc nie scalać i nie wydawać. Historia zmian i checki są dostępne w PR #483.
