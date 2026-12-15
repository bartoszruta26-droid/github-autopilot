# II-3 — selekcja kontekstu

Baza: `14ae520ff84208b048086ce412d5353985d71107` (`main` odczytany 2026-12-15). Gałąź: `ii3-context-20261215`. Niniejsza lista to **plan**, nie wykonanie; status wszystkich zadań NOT_RUN. Zachowaj AGENTS.md i nie powielaj PR #478–#480. PR #478 obejmuje już optymalizacje context.py, benchmark.py oraz ci_diagnostics.py. Dopuszczone jedynie zakresy w obrębie tego repozytorium. Obowiązuje aktualny CI i niezależny przegląd przed scaleniem. Żadna czynność nie uruchamia zewnętrznych agentów ani wydania.

1. [ ] Sprawdzić tożsamość repo i HEAD. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
2. [ ] Weryfikować zakres ścieżek. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
3. [ ] Obsłużyć brakujące wymagane pliki. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
4. [ ] Sprawdzić duplikaty ścieżek. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
5. [ ] Zbadać błędne wartości rozmiaru. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
6. [ ] Zmniejszyć alokacje metadanych. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
7. [ ] Utrzymać deterministyczne sortowanie. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
8. [ ] Zachować kolejność priorytetów. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
9. [ ] Przetestować przekroczenie budżetu. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).
10. [ ] Zmierzć koszty selekcji na syntetycznych danych. **NOT_RUN** — kryterium: udokumentowane wejście syntetyczne, wynik lokalnego testu i dokładny SHA (dla zmian kodu także powtórne uruchomienie CI).


## Checkpoint rozszerzenia II-3 — 2026-12-15

Bazowy `main`: `14ae520ff84208b048086ce412d5353985d71107`. Implementacja (przed zapisaniem tego checkpointu): `e613f482406718c299e07125b7e90ad00ade9181`. Commit testów: `5392670db359ee1a8e981cfdbfd928f0f2d1d413`.

Te punkty dokumentują **etapy działań**, nie dziesięć ukończonych zadań programistycznych. `x` oznacza wykonanie etapu w podanym wąskim zakresie, a nie zatwierdzenie całego przydziału.

1. [x] Potwierdzono main i AGENTS.md
2. [x] Zweryfikowano aktualny HEAD i wspólną bazę
3. [x] Potwierdzono brak przecięcia ścieżek z porównanymi PR
4. [x] Dodano deterministyczne testy P95/MAD
5. [x] Dodano P95, MAD oraz rozstęp czasu selekcji
6. [x] Zachowano rozróżnienie SYNTHETIC od rzeczywistych pomiarów hosta
7. [x] Odtworzono brak P95 na izolowanej poprzedniej logice
8. [x] Sprawdzono izolowane asercje statystyczne po zmianie (nie pełne CI)
9. [ ] Zweryfikować pełne CI na końcowym SHA
10. [ ] Uzyskać niezależny przegląd i potwierdzić brak regresji selektora

**Ograniczenia:** brak uruchomienia niezależnych agentów, Replit nie wykazał dostępnej aplikacji, Context7 zgłosił limit. Nie wykonano kompletnego checkoutu repo w lokalnym środowisku z uwagi na brak dostępu sieciowego; lokalne asercje dotyczyły wyłącznie odtworzonej logiki. CI na nowych SHA pozostaje niepotwierdzone, więc nie scalać i nie wydawać. Historia zmian i checki są dostępne w PR #482.
