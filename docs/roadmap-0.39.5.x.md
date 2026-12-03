# AutoPilot 0.39.5.x — plan wydań i kryteria akceptacji

Numer etapu 0.39.5.N odpowiada wersji manifestu SemVer 0.39.5-N (prerelease); po zakończeniu serii wersja stabilna 0.39.5. Bez metadanych +N jako mechanizmu zwiększania wersji. Nie cofaj wydania i nie zmieniaj identyfikatora ani prywatności wtyczki.

| Etap | Zakres | Bramka |
|---|---|---|
| 0.39.5.1 | Dotychczasowy rdzeń V2: lifecycle, SQLite CAS, recovery, niezależne dowody, kolejka i polityka CI | pełne CI, zgodność manifestów, kontrola pakietu, prywatny readback |
| 0.39.5.2 | Julia Gateway: kontrakt zlecenia, walidacja autoryzacji i korelacji; adaptery Work z jawnym transportem | testy braku transportu, timeout, izolacja, potwierdzone zlecenia |
| 0.39.5.3 | Priorytety portfela repozytoriów i budżet | testy rotacji, limitu, wyczerpania i wznowienia |
| 0.39.5.4 | Watchdog i diagnostyka | testy heartbeat, zawieszenia, nieznanego skutku, zakazu ślepego ponowienia |
| 0.39.5.5 | Zbiorcze raportowanie do Julii | testy liczników, dowodów, prywatności i korelacji |
| 0.39.5.6 | Testy integracyjne całej hierarchii i audyt pakietu | test end-to-end na adapterze testowym, rzeczywiste hosty tylko jeśli dostępne |
| 0.39.5 | Stabilizacja i końcowa weryfikacja | pełne CI, rzeczywisty readback oraz jawne ograniczenia natywnego transportu |

## Stan i sposób wykonania
Punkt wyjścia: PR #39, HEAD 8e21551955cfee1d877fef74cc5e877d592ca177 (24 commity nad bazą feat/0.40-skill-audit). Etap .1 izoluj na gałęzi feat/release-0.39.5-1, bez nadpisywania main i bez przepisywania historii. Nowe prace zaczynaj od zweryfikowanego checkpointu, nie od starego zainstalowanego wydania. Po każdym gotowym etapie: zamroź SHA, sprawdź CI dla niego, porównaj źródło pakietu i aktywne wydanie, wywołaj Plugin Creator z expected_release_id, odczytaj wynik. Nie publikuj przy niezaliczonych bramkach. Wydanie prywatne z gałęzi rozwojowej oznacz jawnie jako prerelease; scalenie wymaga osobnego sprawdzenia i upoważnienia.

Cel użytkownika: do 30 zadań w przebiegu, maksymalnie 45 minut w granicach hosta, zapisy na bieżąco; po każdym zweryfikowanym zadaniu wybierz następne. Nie licz samych commitów, przypadków testowych lub odczytów jako osobnych ukończonych celów. Nie uruchamiaj samoczynnie dodatkowych harmonogramów. Wtyczka jest instruktażowa, lokalny Python nie jest API Julii ani Work. Brak adaptera hosta skutkuje HANDOFF_READY lub BLOCKED, nie fikcyjnym wykonaniem.
