# Tożsamość odroczenia przy łączeniu planów doradczych

Uzupełnienie [opisu stanów odroczeń](advisory-wave-deferral-reporting.md). Projekt tylko do odczytu i raportowania zwykłych prac nad repozytoriami. Nie zmienia wykonania ani nie daje uprawnień.

## Granica istniejących kontraktów

[Lokalny planer](../../autopilot/parallel_wave.py) dopuszcza każdy `taskId` najwyżej raz w wejściu jednej fali. Zwraca mapę `deferred[taskId]` oraz znacznik `ADVISORY_ONLY`. Nie należy łączyć map z dwóch fal przez nadpisanie jednego klucza drugim. [Raport zweryfikowanych przebiegów](../../autopilot/run_reporting.py) rozróżnia ten sam ID zadania w różnych repozytoriach, jeśli istnieją niezależne dowody. To nie znosi ograniczenia planera.

## Propozycja scalenia obserwacji

- Najpierw dopasuj ID odroczenia do wejściowej pozycji **tej samej** fali, z jej repozytorium i gałęzią. Gdy przypisania brakuje lub jest niejednoznaczne, oznacz obserwację jako nierozliczoną. Nie zgaduj po kolejności.
- Do raportu odroczeń zachowaj parę (kanoniczne repozytorium, ID zadania) i oddzielnie gałąź oraz identyfikator obserwacji. Nie zmieniaj wielkości liter gałęzi. Dwa odroczenia tej samej pracy w różnych obserwacjach nie są dwiema pracami.
- Zachowaj `verifiedUnits` wyłącznie dla dowodów zweryfikowanego wykonania. Nie dołączaj odroczeń do danych wejściowych tego licznika. Gdy brak obserwacji, raportuj nieustalone zamiast zera.

| Próba syntetyczna | Oczekiwany wynik |
| --- | --- |
| Repo A i repo B, osobne fale, ten sam `taskId`, różne powody odroczenia. | Oba wpisy zachowane. Licznik wykonanych prac nie rośnie. |
| Dwie fale z `Owner/Repo` i `owner/repo`, to samo zadanie. | Jedna kwalifikowana tożsamość zadania, dwie odrębne obserwacje. |
| W odpowiedzi jest ID nieobecny we wejściu fali. | Stan nierozliczony; brak przypisania i brak wpływu na wykonanie. |
| Pierwsza fala odracza zadanie, druga ma niezależny dowód wykonania. | Jedno zweryfikowane zadanie; wcześniejsze odroczenie pozostaje historią. |

To kryteria przyszłego testu adaptera. Wpisy syntetyczne nie są logiem uruchomienia integracji ani rzeczywistym przydziałem.
