# Android — porównanie trybu mobilnego i pełnego

Nie przypisuj zmiany formatu raportu do naprawy zawieszania aplikacji. Użyj rzeczywistego urządzenia i autoryzowanego mechanizmu pomiarowego; sam fakt używania aplikacji na Androidzie nie jest pomiarem jej wydajności.

- FULL: VERBOSE 3/DEBUG 3; MOBILE: jawnie wybrany MOBILE-VERBOSE, zachowujący te same dowody, zakres i pozostałe ustawienia. W osobnym benchmarku A/B porównuj AutoPilot włączony/wyłączony (benchmark.md); nie mieszaj eksperymentów.
- Co najmniej trzy niezależne pary z tej samej wersji, modelu, klasy urządzenia, SHA początkowego, zakresu i protokołu, na odrębnych gałęziach i z odrębnymi dowodami. Z góry ustal metodę, próg i sposób zliczania zacięć oraz porównywalną przyczynę zakończenia. Rozróżnij reakcję interfejsu od czasu sieci, generowania, oczekiwania CI i limitów.
- Mierz elapsedSeconds, uiStalls, uiStallMs, verifiedUnits, regressions, interventions, reads, writes. Brak wiarygodnego pomiaru to null. Nie zliczaj wrażenia użytkownika jako milisekund ani nie wymyślaj telemetrii. Nie zbieraj prywatnych danych urządzenia bez zgody; wystarcza zanonimizowana klasa urządzenia.
- `autopilot.android_benchmark.analyze_android` zwraca mediany FULL/MOBILE i mediany różnic w parach, pokrycie i powody wyłączeń. Nie miesza HOST i SYNTHETIC; hostEvidenceReady jest tylko bramką kompletności, nie dowodem przyczynowym lub potwierdzeniem naprawy. Wynik wymaga niezależnego sprawdzenia rzeczywistych dowodów. E58 pozostaje NOT_RUN bez faktycznego pomiaru na Androidzie.
- Brak zegara, obserwacji UI lub uprawnień oznacza ograniczenie pomiaru. Nie uruchamiaj testów na urządzeniu, nie instaluj aplikacji ani nie zmieniaj ustawień bez odpowiedniej autoryzacji.
