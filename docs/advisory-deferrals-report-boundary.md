# Odroczenia planera: granica między planem a raportem wykonania

Projekt odbioru pomocnika `autopilot.advisory_deferrals.collect_deferrals`. Nie jest instrukcją uruchamiania zadań i nie opisuje funkcji już podłączonej do hosta.

| Pozycja | Co znaczy | Czego z niej nie wyliczać |
| --- | --- | --- |
| `matched` | Powód odroczenia i jego przypisanie do jednej pozycji z tej samej obserwacji, z repozytorium i dokładną nazwą gałęzi. | Ukończonych prac, wykonanych prób, czasu i kosztów. |
| `unresolved` z `UNKNOWN` | Identyfikatora nie da się przypisać w tej obserwacji. | Nie przenoś przypisania z wcześniejszej fali. |
| `unresolved` z `AMBIGUOUS` | W tej obserwacji jest więcej niż jedno pasujące przypisanie. | Nie wybieraj pierwszej pozycji na podstawie kolejności wejścia. |

## Odbiór przyszłego widoku

1. Uruchom próbę z fikcyjnymi obserwacjami, w których to samo ID występuje w dwóch repozytoriach, a trzecia fala nie ma lokalnego przypisania. Sekcja planera powinna oddzielić oba rozpoznane odroczenia od trzeciego, nieustalonego wiersza.
2. Bez zapisów wykonania raport ma nadal pokazywać `verifiedUnits=0` i brak oszacowania tempa. Sprawdź to również po dodaniu odroczeń z kolejnych fal. Liczba odroczeń to nie liczba unikalnych zadań.
3. Nie kieruj wierszy planera do `summarize_runs`. Najpierw ustal, kto może zobaczyć przypisane repozytoria, gałęzie i identyfikatory: pomocnik przypisuje obserwacje, ale nie wydaje uprawnień do ich ujawniania. W widoku bez potwierdzonego zakresu nie pokazuj tych pól ani niesprawdzonej treści powodów.
4. Sama zmiana podsumowania nie wysyła żądań, nie otwiera ponownych prób i nie rezerwuje zadań. Testy tego pomocnika nie dowodzą takiego zachowania w hoście, dopóki widok nie zostanie podłączony i osobno sprawdzony.

Punkty odniesienia: [przypisywanie odroczeń](../autopilot/advisory_deferrals.py), [agregacja wykonania](../autopilot/run_reporting.py) i [regresje rozdzielenia](../tests/test_advisory_deferrals.py).
