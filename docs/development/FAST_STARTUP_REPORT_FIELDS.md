# FAST-BOOT: znaczenie pól raportu inicjalizacji

Status: dokumentacja deweloperska i oczekiwany kontrakt prezentacji. Nie zmienia instrukcji hosta ani istniejących bram autoryzacji.

W dokładnym `autopilot/initialization.py` (blob 05b682265d19a937ccb6fbb37446ffe6d2e6b08e) `repositoryReady` jest wartością klasyfikacji widoczności GitHub. Nie jest odpowiednikiem potwierdzonego dostępu do repozytorium. `canProceed` oznacza wyłącznie decyzję planera dla przekazanych obserwacji, a nie uruchomiony zapis. `nextAction` wyjaśnia, dlaczego operacja oczekuje. Poniżej wynik wykonania helpera lokalnie na danych syntetycznych.

| Obserwacje wejściowe | repositoryReady | canProceed | nextAction |
|---|---|---|---|
| GitHub AVAILABLE, brak jawnego zakresu | true | false | REVIEW_AUTHORIZATION |
| GitHub AVAILABLE, zakres potwierdzony, dostęp nieustalony | true | false | CHECK_TARGET_ACCESS |
| GitHub AVAILABLE, dostęp odmówiony | true | false | STOP_DEPENDENT_WORK |
| Dostęp potwierdzony, nie odczytano celu | true | false | READ_TARGET |
| Cel odczytany, wymagany Replit NOT_CONNECTED | true | false | REVIEW_CONNECTION |
| Cel odczytany, Replit NOT_CONNECTED, lecz niewymagany | true | true | EXECUTE_NEXT_TASK |
| GitHub UNAVAILABLE, zakres potwierdzony | false | false | DISCOVER_REQUIRED |

## Propozycja prezentacji

- „GitHub: narzędzie zaobserwowane” tylko przy `repositoryReady=true`; osobno wynik sprawdzenia zakresu i dostępu.
- „Następny krok” zgodny z `nextAction` i polem `integration`. W przypadku CHECK_TARGET_ACCESS nie drukować potwierdzenia dostępu.
- `deferredNames` to integracje niepotrzebne dla wybranego zadania, nie lista zainstalowanych ani uruchomionych integracji.
- `EXECUTE_NEXT_TASK` nie jest wynikiem zrealizowanego zadania. Nadal potrzebne są faktyczna autoryzacja konkretnego działania, wykonanie, trwały wynik i weryfikacja.

Odczyt źródłowy `references/initialization.md` już rozróżnia status narzędzia od uprawnień, natomiast w `autopilot/run_reporting.py`, `autopilot/profile_loop_cli.py` i `autopilot/startup_diagnostics.py` nie zaobserwowano użycia tych dwóch nazw pól. Nie jest to dowód, że inne hosty nie mogą ich konsumować. Nie potwierdzono renderowania tego raportu przez natywny Chat.

Test: lokalnie 24/24 istniejących testów `tests/test_initialization.py` (blob c2deef8872b67b212ab5f6374daad16193a719e3) oraz siedem powyższych obserwacji. Nie aktywowano wtyczek, nie użyto zewnętrznych usług ani nie uruchomiono zaplanowanego hosta.
