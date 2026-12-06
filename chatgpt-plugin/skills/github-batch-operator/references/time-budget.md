# Tryb czasowy 0.39

- COUNT: cel adaptacyjny (domyślnie 24), nie twardy limit.
- TIME: pracuj przez N minut albo do konkretnej godziny. Liczba jednostek jest wynikiem, nie warunkiem zatrzymania.
- HYBRID: czas i jawny twardy limit liczby jednostek; zakończ rozpoczynanie nowych operacji przy pierwszym ograniczeniu.

1. Przed inicjalizacją odczytaj wiarygodny aktualny czas z dostępnego zegara hosta lub narzędzia czasu. Nie zgaduj z daty, tokenów, czasu commitu. Przy braku zegara nie rozpoczynaj pracy deklarowanej jako czasowa; raportuj OBSERVE_CLOCK.
2. Ustal startedAt, deadlineAt i lastObservedAt w ISO 8601 z przesunięciem UTC. Zapisuj w UTC. Czas względny: 1–1440 całych minut. Dla „do 18:30” ustal konkretną datę i strefę (np. Europe/Warsaw); nie zgaduj niejednoznacznego terminu podczas zmiany czasu. Termin musi być przyszły i najwyżej 24 h od startu.
3. Przed każdą jednostką i przed mutacją, długim testem, delegowaniem lub ponowieniem sprawdź świeży zegar. Po każdej jednostce zapisz dowody, kolejkę i lastObservedAt w autoryzowanym checkpointcie. Nie resetuj deadlineAt podczas wznowienia, zmiany celu ani hosta. Nowy budżet tylko dla nowego autoryzowanego uruchomienia. Zegar cofający się oznacza CLOCK_REGRESSED: odśwież obserwację, nie przyznawaj sobie dodatkowego czasu.
4. RUNNING: kontynuuj w zakresie, także po osiągnięciu 24. DRAIN: opcjonalna rezerwa na krótkie odczyty kontrolne i zapis przed terminem; nie rozpoczynaj nowych zadań. TIME_END: nie rozpoczynaj nowych operacji, zachowaj ACTIVE/VERIFY do uzgodnienia. Jeżeli narzędzie już działa, a host nie pozwala go anulować, po jego powrocie odnotuj przekroczenie czasu i nie powielaj zapisu. TIME_DRAIN oznacza wcześniejsze zamknięcie nowych prac z powodu rezerwy.
5. Nie czekaj bezczynnie tylko po to, aby zużyć czas. COMPLETE wcześniej, jeśli cały zakres wykonany, BLOCKED przy udokumentowanej blokadzie, USER_STOP na polecenie użytkownika. Nie gwarantuj pracy po zakończeniu sesji. Raportuj rzeczywiste czasy, ukończone jednostki, ostatni SHA i stan wznowienia.
6. Pomocniki autopilot.time_budget.start_budget/observe_budget oraz continuity.decide_run oceniają przekazane obserwacje; nie odczytują zegara hosta automatycznie, nie uruchamiają timera ani nie anulują wywołań. Zewnętrzny wykonawca może dodatkowo stosować zegar monotoniczny i timeout per operacja; nie utożsamiaj tego z dostępnymi funkcjami ChatGPT.

Przykład: „@GitHub AutoPilot pracuj przez 8 minut, zapisuj wyniki na bieżąco, VERBOSE 4, DEBUG 4”. Odczytaj rzeczywistą godzinę startu i oblicz termin, nie używaj przykładowej godziny jako obserwacji.

**LIVE-CLOCK-0.39.3 — znaczniki czasu.** Każdy komunikat i raport opatruj rzeczywiście zaobserwowanym czasem ISO 8601 (UTC w danych, Europe/Warsaw w prezentacji, z przesunięciem UTC). Brak zegara oznacz jako nieznany, nie zgaduj. W TIME/HYBRID domyślnie co 1 minutę (jawny wybór 1–5 minut) przy najbliższej dostępnej obserwacji możesz wysłać znacznik 🤖 🕒 z godziną. Utrwal ostatni wyemitowany znacznik obok budżetu; nie resetuj deadlineAt, nie nadrabiaj fikcyjnych znaczników i nie licz ich jako zadań. Nie przerywaj prac, nie czekaj dla samej emisji, nie obiecuj emisji w trakcie blokującego wywołania. Po TIME_END nie rozpoczynaj nowych operacji. Szczegóły: references/time-budget.md i references/reporting.md.

`autopilot.live_clock.time_marker` ocenia upływ od ostatniego znacznika (lub startu), używa observe_budget, zwraca najwyżej jeden znacznik i aktualizowany lastMarkerAt. Zachowuj zwrócony budżet oraz lastMarkerAt w prywatnym stanie wykonawcy. Nie zapisuj do trójpolowego timeBudget dodatkowego pola. Zegar cofający się, brak obserwacji lub TIME_END nie emitują znacznika. To funkcja kooperacyjna, nie timer hosta.

## Walidacja 0.39.4
Odrzuć nieprawidłowe przesunięcia strefy, np. +00:60. Godziny przesunięcia 00–23, minuty 00–59. Przy aktualizacji istniejącego checkpointu zachowaj pierwotny start i termin oraz niemalejącą ostatnią obserwację. Nie usuwaj budżetu w celu kontynuacji po terminie.

## 0.39.5-3 — budżet portfela
W trybie z jawnym limitem rozpoczęć stosuj references/portfolio-budget.md. Odróżniaj rozpoczęcia od ukończonych jednostek. Dopuszczaj nowe zadanie, tylko jeśli szacowany czas mieści się w pozostałym czasie po odjęciu rezerwy i limit nie został wyczerpany. Nie uzupełniaj limitu po awarii. Zegar hosta i rzeczywiste pomiary pozostają zewnętrznymi obserwacjami.

DEFAULT-PROFILE-V2: w każdym trybie stosuj także kooperacyjny przerywnik 60 s od ostatniego komunikatu zgodnie z default-profile.md. Nie zmieniaj całkowitego deadlineAt.


## DEFAULT-TIME-45-V2
DEFAULT-TIME-45-V2: w nowym autoryzowanym przebiegu wykonawczym domyślnie ustal 45 minut (2700 s) od rzeczywistego czasu otrzymania polecenia przez hosta, jeśli dostępny; w przeciwnym razie użyj pierwszej wiarygodnej obserwacji zegara przed inicjalizacją i jawnie oznacz FIRST_OBSERVATION. Nie wymyślaj czasu rozpoczęcia. Zapisz startedAt/deadlineAt/lastObservedAt i nie przesuwaj terminu przy wznowieniu, nowym celu ani zmianie wersji. Jawny inny czas lub jawny COUNT ma pierwszeństwo; istniejący zapisany budżet pozostaje niezmienny. Liczby wersji/prac/zadań/commitów są celami planowania, nie twardym limitem, chyba że użytkownik jawnie ustala limit. Dopóki jest czas i bezpieczna autoryzowana praca, wybieraj następny gotowy cel z roadmapy; nie kończ po osiągnięciu samej liczby. Każdy nowy commit ma do 480 s, ograniczone również przez pozostały czas i rezerwę. Nie rozpoczynaj operacji po TIME_END; brak świeżego zegara wymaga OBSERVE_CLOCK. Zakończenie wcześniej jest dopuszczalne przy udowodnionym wyczerpaniu zakresu, blokadzie, poleceniu stop lub ograniczeniu hosta. Nie obiecuj 45 minut działania ani pracy w tle.
`autopilot.time_budget.command_budget` rozwiązuje domyślny budżet, jawne nadpisania i wznowienie. `commit_admission` oblicza dopuszczalny timeout do 480 s w granicach pozostałego czasu. Obie funkcje wymagają przekazanych obserwacji, nie uruchamiają timera ani nie anulują operacji.

## DEFAULT-PROFILE-V2 / HOST-EXECUTION-CONTRACT-V6
Stosuj aktualny kanoniczny profil github-batch-operator. Pierwszy przebieg naprawczy, drugi i kolejne rozwojowe: jedna aktywna wersja × 12 prac × 12 zadań × do 12 merytorycznych commitów na zadanie. Jeden termin 45 min (jawne ustawienie ma pierwszeństwo), do 480 s na commit, VERBOSE po każdym rzeczywistym commicie z SHA, statusem readback/CI i następnym krokiem. Nie resetuj terminu, nie twórz sztucznych commitów; zachowaj checkpoint i kontynuuj w granicach zakresu i możliwości wykonawcy. Domyślne błędy przejściowe: do trzech prób, przerwy 5/15 s; błąd utrwalenia stanu nie jest błędem dostawcy. Brak rzeczywistego timera oznacza brak potwierdzonej pauzy.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, cel czterech przebiegów, dalsze do pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.


CHECKPOINT-OBSERVATION-GAP-V1: w lokalnym profile_command porównaj pierwszy faktyczny odczyt czasu z zapisanym lastObservedAt checkpointu. Raportuj checkpointObservationGapSeconds, a przy ≥30 s oznacz cause=UNKNOWN. To różnica zaobserwowanych znaczników ściennych, nie czas pracy, dowód restartu, pauzy ani zawieszenia. Brak lub regres zegara daje null i zwykłą bramkę OBSERVE_CLOCK/CLOCK_REGRESSED. Nie resetuj terminu, prób ani checkpointu, nie uruchamiaj po TIME_END.
