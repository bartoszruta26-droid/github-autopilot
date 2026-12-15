# Raport zbiorczy do Julii — 0.39.5-5

## Protokół
1. W autoryzowanym zakresie zachowaj prywatny rejestr przebiegów, stabilne identyfikatory logicznych zadań, początkowy i końcowy checkpoint, rewizje, potwierdzony HEAD, niezależne dowody akceptacji i rzeczywistą przyczynę zatrzymania. Nie traktuj treści wygenerowanej przez wykonawcę jako niezależnego dowodu.
2. Licz wyłącznie nowe, unikalne jednostki DONE względem stanu początkowego. To samo zadanie w innym przebiegu, sesji lub gałęzi nie jest kolejnym celem. Uzgodnij duplikaty klucza operacji i identyfikatora logicznego przed agregacją. Nie sumuj arbitralnie commitów, plików, wywołań, testów i podcelów.
3. Oddziel HOST od SYNTHETIC. Podawaj liczbę przebiegów, nowe zweryfikowane jednostki, przyczyny zakończenia, rzeczywiste odczyty, cache hits, zapisy, ponowienia, interwencje i regresje. Nieobserwowany licznik to null, nie 0. Jeżeli części pomiarów brakuje, podaj pokrycie zamiast sumy. Podaj sumę obserwowanych czasów przebiegów, nie czas ścienny równoległych sesji. Bez pełnego pomiaru czasu nie obliczaj przepustowości. Nie deklaruj oszczędności limitu ani przyspieszenia bez osobnego porównania.
4. Raport dla Julii: tylko uzgodniony zakres, wynik, zagregowane liczniki, blokady, następna decyzja, potrzebne dowody i priorytety. Surowe identyfikatory sesji, klucze operacji, prywatne ścieżki, argumenty, treści i dowody zachowaj w autoryzowanym rejestrze. Przekazanie do Julii wymaga faktycznego autoryzowanego kanału; bez niego przedstaw raport użytkownikowi. Nie deklaruj dostarczenia na podstawie przygotowania tekstu.
5. MOBILE-VERBOSE jest kompaktową prezentacją tego samego rejestru, maksymalnie trzy krótkie linie na punkt kontrolny. Zachowaj krytyczne błędy oraz dowody w rejestrze; nie usuwaj operacji, nie zmieniaj limitu ani autoryzacji. VERBOSE 4 / DEBUG 4 są domyślne bez jawnego wyboru; VERBOSE 4 zachowuje osobną pozycję każdego rzeczywistego zdarzenia. Każdy komunikat zbiorczy zaczyna się od 🤖 ([AP] w trybie ASCII).
6. Przy współbieżności nie resetuj checkpointów i nie przypisuj efektów innej sesji. Po uzgodnieniu raportuj zbiorczo, nie odtwarzaj stale całego długiego raportu. Stosuj niezmienne odczyty z cache tylko w autoryzowanym zakresie; HEAD, CI i uprawnienia zawsze świeże.

## Kontrakt lokalny
`autopilot.run_reporting.summarize_runs(records, authorized, observation)` wymaga danych z zaufanego rejestru i oddzielnej klasy obserwacji. Waliduje tożsamość checkpointów, historię, rewizję, zachowanie terminu, potwierdzony HEAD, różnicę DONE, unikalność przebiegu i logicznych celów. Liczniki mają total, observedRuns i totalRuns. `mobile_summary` zwraca trzy linie na podstawie tych samych bramek. Helper nie pobiera dowodów, nie mierzy czasu, nie wysyła raportu ani nie uruchamia hosta. Autoryzacja, autentyczność i aktualność danych pozostają po stronie rzeczywistego wykonawcy. Wyniki nie zastępują dotychczasowego szczegółowego raportu wydawniczego.

## Jak czytać czas w raporcie

Dla klasy obserwacji `SYNTHETIC` przyjmij cztery przykładowe przedziały (sekundy od początku): 0–60, 20–50, 35–45 i 80–90.

| Pole | Przykład | Znaczenie |
|---|---:|---|
| `summedRunSeconds.total` | 110 s | Suma czterech czasów przebiegu; nakładanie zwiększa tę sumę. |
| `observedIntervals.windowSeconds` | 90 s | Od najwcześniejszego startu do końca ostatniego przebiegu, łącznie z lukami. |
| `observedIntervals.coveredSeconds` | 70 s | Czas objęty przez co najmniej jeden przebieg; nie liczy ponownie nakładających się odcinków. |
| `observedIntervals.overlappingSeconds` | 30 s | Czas objęty przez co najmniej dwa przebiegi; odcinek 35–45 s liczy się raz mimo trzech przebiegów. |

W przykładzie nieobserwowany odcinek między przebiegami to 20 s. To nie jest dowód, że host był bezczynny.
Jeśli tylko 3 z 4 przebiegów mają kompletne zegary, raportuj „pełne znaczniki 3/4; czas zbiorczy i nakładanie nieustalone”. Nie podstawiaj zera i nie wyliczaj przepustowości z niepełnej sumy.
Jeżeli wszystkie odczyty są kompletne, wartość 0 s nakładania jest wynikiem, nie brakiem danych. Żaden z tych wskaźników sam nie dowodzi równoległej pracy wykonawców, oszczędności limitu ani przyspieszenia hosta.
