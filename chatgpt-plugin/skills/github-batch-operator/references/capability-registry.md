# Rejestr możliwości 0.29

Po initialization.md utwórz rejestr bieżącej sesji. Zapisz nazwę i stabilną tożsamość integracji, zakres możliwości, status, dowód dostępności, autoryzację konkretnych czynności i koszt względny. Status dostępności nie nadaje uprawnień. Nie utożsamiaj wpisu katalogowego z odczytem umiejętności, odczytu z wykonaniem ani nazwy z autentycznym narzędziem.

1. Wyznacz wymagane możliwości (np. repo.read, repo.write, ci.read, code.review, docs.lookup, workflow.plan). Ustal konkretne kryterium akceptacji. Nie wymyślaj narzędzi.
2. Rozpoznaj rzeczywiście udostępnione schematy i potrzebne umiejętności. Dla każdej możliwości wymagaj aktualnego dowodu i autoryzacji. Gdy integracja ma różne uprawnienia dla różnych czynności, uwzględnij wyłącznie potwierdzone możliwości. Nie przekazuj sekretów ani danych projektu do katalogu.
3. Odrzuć nieaktualne obserwacje, UNKNOWN, INSTALLED bez dostępności, brak dowodu lub uprawnień. Rozwiąż konflikt aliasów; sama nazwa nie uwierzytelnia dostawcy. Repozytorium zapisuj wyłącznie oficjalnym GitHub; Plugin Creator tylko na jawne polecenie i po weryfikacji tożsamości.
4. Wybierz dostępnego dostawcę pokrywającego najwięcej pozostałych potrzeb; przy remisie preferuj mniejszy koszt względny i stabilną kolejność. Powtórz do pokrycia potrzeb lub braku kandydatów. Nie nazywaj tej heurystyki gwarancją minimalnej liczby narzędzi. Gdy koszt jest nieznany, nie przypisuj mu wymyślonej wartości pieniężnej.
5. Odczytaj tylko potrzebne instrukcje i schematy. Nie ładuj całej biblioteki umiejętności naraz. Przy brakującej możliwości zgłoś BLOCKED dla zależnego zadania, kontynuuj niezależne. Nie deklaruj automatycznej instalacji lub aktywacji.
6. Raportuj wybrane integracje, pokryte możliwości, braki i podstawę pominięcia. Zmiana sesji, uprawnień lub zakresu wymaga ponownej weryfikacji. Nie zapisuj poufnych dowodów w publicznym repozytorium.

Pomocniczy autopilot.registry.select_capabilities realizuje deterministyczną heurystykę na danych wejściowych. Nie jest mechanizmem hosta i nie uwierzytelnia samodzielnie obserwacji. Inspiracje koncepcyjne: Qwen Code (wybór umiejętności), Goose (rejestr rozszerzeń), Codex CLI (selektywne instrukcje). Implementacja własna, bez zapożyczeń kodu.

## Utrzymanie 0.39.5
Identyfikatory możliwości mają kanoniczne małe segmenty ASCII, oddzielone kropkami; nie poprawiaj niekanonicznych wejść przez zgadywanie. Całe przestrzenie repo i ci, także nazwy bez kropki, wymagają oficjalnego GitHub; plugin wymaga Plugin Creator i jawnego polecenia. Nazwy dostawców z niedozwolonymi znakami sterującymi odrzuć. To ograniczenie doboru, nie uwierzytelnienie dostawcy.

## 0.39.5 — tożsamość sesji
Zarówno bieżący identyfikator sesji, jak i identyfikatory obserwacji kandydatów muszą być niepustymi dosłownymi ciągami bez znaków sterujących ASCII i DEL. Nie normalizuj ich ani nie dopasowuj przybliżeniem; odmienna poprawna sesja pozostaje STALE_SESSION.
