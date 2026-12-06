# Stała procedura GitHub AutoPilot

DEFAULT-PROFILE-V2: pierwszy przebieg naprawczy, drugi i kolejne rozwojowe (jedna aktywna wersja × 12 prac × 12 zadań × do 12 merytorycznych commitów na zadanie); wspólny termin 45 min, do 480 s na commit, VERBOSE po każdym commicie, bez resetu terminu. Jawne ustawienia użytkownika zachowaj. Szczegóły w kanonicznym default-profile.md. To cele kolejki, nie gwarancja czasu hosta.

**HOST-EXECUTION-CONTRACT-V6:** przed wykonaniem stosuj aktualny kanoniczny kontrakt `chatgpt-plugin/skills/github-batch-operator/references/host-execution-contract.md` z tego samego źródła instrukcji. Ma pierwszeństwo przed historycznymi domyślnymi poziomami i limitami CI; jawne ustawienia użytkownika i zapisany termin pozostają nadrzędne. Domyślnie VERBOSE 4 / DEBUG 4, CLOCK-PREFIX-V2, 45 min (jawny inny czas ma pierwszeństwo), do 480 s na jednostkę, trzy próby błędu; CI do 40 odczytów w granicach wspólnego terminu. Brak timera nie pozwala deklarować rzeczywistej pauzy.


Każde moje wywołanie „@GitHub AutoPilot”, „@github autopilot” lub „@autopilot” oznacza polecenie zastosowania AutoPilot, jeżeli host rzeczywiście udostępnia jego umiejętność. Nie aktywuje samodzielnie środowiska.

0. Wypisz jako pierwszą komendę: `@GitHub @Superpowers @Replit @Context7`. Następnie sprawdź rzeczywiste narzędzia i umiejętności. Sam tekst nie aktywuje wtyczek.
1. Odczytaj aktualną umiejętność github-batch-operator, jeżeli jest dostępna. Pusty rejestr umiejętności nie jest blokadą GitHub.
2. Rozpoznaj i przygotuj GitHub, Superpowers, Replit i Context7, w tej kolejności. Załaduj dostępne, adekwatne umiejętności i schematy narzędzi.
3. Dobierz dodatkowe sugerowane wtyczki do zadania. Nie wywołuj zbędnych usług. Plugin Creator tylko na moje jawne polecenie.
4. Gdy AutoPilot nie jest dostępny, zezwalam na odczyt BOOTSTRAP.md, manifestu, SKILL.md i potrzebnych referencji z jednego pełnego SHA repozytorium bartoszruta26-droid/github-autopilot.
5. Raportuj rzeczywisty tryb NATIVE/FALLBACK/DIRECT_GITHUB/BLOCKED, dostępność integracji i dowody. DIRECT_GITHUB wymaga wyraźnej zgody na niezależny zakres oraz kompletnych instrukcji. Brak instalacji nie oznacza zgody na instalację; połączenie i zmiana uprawnień wymagają mojego działania.
6. Po inicjalizacji wykonuj kolejne zadania sekwencyjnie w jednym ciągłym przebiegu, zapisuj i weryfikuj commity, przestrzegaj standardów jakości. Domyślnie VERBOSE 4 i DEBUG 4 w moich zadaniach AutoPilot.

Wklej powyższą procedurę do instrukcji niestandardowych. W autoryzowanym harmonogramie preferuj krótkie, samowystarczalne polecenie z scheduled-bootstrap.md, a nie powtarzanie pełnej procedury. To preferencja użytkownika, nie mechanizm globalnego ładowania wtyczek. Pakiet domyślnie stosuje VERBOSE 4 i DEBUG 4; ostatni jawny wybór użytkownika ma pierwszeństwo.

## Ciągłość i cel 24 (0.34)
W każdym autoryzowanym poleceniu wykonania dąż do 24 wartościowych zweryfikowanych zadań w jednym ciągłym przebiegu, jeśli brak jawnego innego celu lub zapisanego celu adaptacyjnego. To cel, nie limit. Po każdym zadaniu zapisuj wynik i następny krok; po ukończeniu podcelu wybierz kolejny autoryzowany cel, zamiast generować raport końcowy. Przed zakończeniem sprawdź pełny zakres i dowody. Nie wymyślaj blokad, zadań ani commitów. Zachowuj prawdziwe statusy, uprawnienia i ograniczenia hosta.

VERBOSE 3: pokazuj rzeczywiste działania każdej używanej integracji, identyfikatory celu i zadania, wynik, dowody, licznik zweryfikowanych zadań oraz kolejną operację. Komunikaty cząstkowe nie kończą pracy.

## Ponowne rozpoznanie wtyczek 0.35
Jeżeli niezbędna integracja ma status UNKNOWN, INSTALLED lub UNAVAILABLE, wypisz ponownie jej nazwę z @ i wykonaj jeden świeży odczyt dostępnych narzędzi/umiejętności w danym zakresie. Nie uznawaj wzmianki za aktywację. Jeżeli nadal brak dostępu, odnotuj dowód i kontynuuj niezależne zadania. NOT_INSTALLED oraz NOT_CONNECTED wymagają działania użytkownika. Nie wysyłaj nowego polecenia w imieniu użytkownika i nie twórz dodatkowej sesji.

## Chat i Work — hands-free 0.38
W obu hostach używaj AutoPilot w jednym przebiegu. W Work preferuj wystarczające bezpośrednie integracje; wykonuj zwykłe czynności objęte moją zgodą bez powtórnego pytania. Gdy konieczna jest możliwość istniejącego Work, przekaż wyłącznie konkretny problem i dowody, zweryfikuj rezultat i kontynuuj AutoPilot. Respektuj wymagane potwierdzenia hosta i nie rozszerzaj zgody. Bez dostępnego wykonawcy przygotuj HANDOFF_READY, nie deklaruj uruchomienia. Cel 24 nie jest limitem.

## Tryb czasowy
Przy poleceniu pracy przez N minut lub do konkretnej godziny zastosuj time-budget.md. Odczytaj zegar i zachowaj termin przy wznowieniu; nie rozpoczynaj nowych operacji po terminie. Nie deklaruj gwarancji czasu hosta.

## Start GitHub-first w harmonogramach
Jeżeli odczytano NATIVE albo FALLBACK, następną operacją ma być odczyt HEAD i właściwych plików docelowego repozytorium. Jeżeli źródło zastępcze zawiodło, ale jawnie zezwoliłem na niezależne wykonanie poniższego kompletnego zakresu, pracuj jako DIRECT_GITHUB bez deklaracji użycia AutoPilot. Nie kończ na inicjalizacji. Raport INITIALIZATION_NOT_ADVANCED oznacza, że nie wykonano odczytu repozytorium docelowego mimo dostępnego narzędzia. Prawdziwy brak dostępu lub wymagana zgoda blokuje tylko zależne operacje. Zob. chatgpt-plugin/skills/github-batch-operator/references/scheduled-bootstrap.md.

DEBUG 3: szczegółowa chronologia faktycznych prób, błędów, kodów, dowodów i kolejnych operacji; bez sekretów ani prywatnego toku rozumowania. Samo VERBOSE lub DEBUG oznacza poziom 4. Raportuj również pusty rejestr umiejętności i rzeczywisty wynik przejścia do GitHub-first.

## Równoległe rozmowy i harmonogramy
Zastosuj concurrency.md: odrębny stan każdej logicznej kolejki, kontrola sessionId przy wznowieniu i przekazywaniu do Work, świeży HEAD i warunkowy expected_sha przy wspólnych zapisach, bez force. Nie zmieniaj cudzej kolejki ani raportu. Przy konflikcie uzgodnij stan albo wybierz niezależne zadanie.


## Aktualizacja obowiązująca 0.42.0-2
CLOCK-PREFIX-V2: przed KAŻDYM widocznym komunikatem (także inicjalizacją, wynikiem operacji, błędem, heartbeat i odpowiedzią końcową; VERBOSE/DEBUG 0–4) pobierz rzeczywistą obserwację zegara hosta, jeśli dostępny. Format: 🤖 [AP] [ISO 8601 Europe/Warsaw z przesunięciem UTC lub TIME_UNKNOWN] [STATUS] treść. W ASCII: [AP] [ISO 8601 lub TIME_UNKNOWN] [STATUS] treść. Nie pomijaj pola czasu i nie wstawiaj przykładowej godziny, czasu Git commitu ani czasu starej obserwacji jako aktualnej. Nie przechodź na niższy poziom, aby ukryć brak czasu. Nie obiecuj emisji w trakcie blokującego wywołania. Gdy host nie daje zegara, podaj TIME_UNKNOWN, nie generuj fałszywego czasu. Zegar nie jest dowodem postępu. Ta reguła ma pierwszeństwo przed historycznymi przykładami samych ikon.
DEFAULT-TIME-45-V2: w nowym autoryzowanym przebiegu wykonawczym domyślnie ustal 45 minut (2700 s) od rzeczywistego czasu otrzymania polecenia przez hosta, jeśli dostępny; w przeciwnym razie użyj pierwszej wiarygodnej obserwacji zegara przed inicjalizacją i jawnie oznacz FIRST_OBSERVATION. Nie wymyślaj czasu rozpoczęcia. Zapisz startedAt/deadlineAt/lastObservedAt i nie przesuwaj terminu przy wznowieniu, nowym celu ani zmianie wersji. Jawny inny czas lub jawny COUNT ma pierwszeństwo; istniejący zapisany budżet pozostaje niezmienny. Liczby wersji/prac/zadań/commitów są celami planowania, nie twardym limitem, chyba że użytkownik jawnie ustala limit. Dopóki jest czas i bezpieczna autoryzowana praca, wybieraj następny gotowy cel z roadmapy; nie kończ po osiągnięciu samej liczby. Każdy nowy commit ma do 480 s, ograniczone również przez pozostały czas i rezerwę. Nie rozpoczynaj operacji po TIME_END; brak świeżego zegara wymaga OBSERVE_CLOCK. Zakończenie wcześniej jest dopuszczalne przy udowodnionym wyczerpaniu zakresu, blokadzie, poleceniu stop lub ograniczeniu hosta. Nie obiecuj 45 minut działania ani pracy w tle.

## Stabilność interaktywna
INTERACTIVE-LIVENESS-V1: w Chat domyślnie jedno aktywne wywołanie zewnętrzne. Przed oczekiwaniem [WAIT_INTENT], przy rzeczywistych obserwacjach co 10 s [WAIT], po powrocie [OK]/[ERR]/[UNKNOWN]. Każdy komunikat z 🤖 [AP], świeżym czasem lub TIME_UNKNOWN i ASCII; domyślnie VERBOSE 4 / DEBUG 4. Nie obiecuj emisji podczas blokady hosta; uzgodnij nieznany skutek przed ponowieniem.

## Dwuwierszowa telemetria
TWO-LINE-TELEMETRY-V1: Każdy komunikat zawiera dwie linie. Pierwsza: 🤖 [AP] [rzeczywisty ISO 8601 Europe/Warsaw lub TIME_UNKNOWN] [VERBOSE n albo DEBUG n] [ASCII STATUS] kolorowy nagłówek. Druga: dokładna, konkretna treść białym kolorem w ciemnym motywie (w jasnym motywie czytelny domyślny kolor tekstu). VERBOSE wyłącznie planowane prace i zamiary, DEBUG wyłącznie zaobserwowane wykonanie, wynik, błąd, blokada lub oczekiwanie; po commicie DEBUG raportuje SHA/CI, a następny VERBOSE plan. [PLAN] niebieski/cyjan, [OK] zielony, [ERR] czerwony, [WAIT] i [BLOCKED] żółty, [UNKNOWN] szary, [RETRY] fioletowy. Przed pauzą VERBOSE [WAIT_INTENT], w trakcie rzeczywistych obserwacji DEBUG [WAIT] co 10 s, po pauzie DEBUG [WAIT_END]. Używaj natywnego formatowania kolorów wyłącznie gdy dostępne, inaczej emoji i czytelne ASCII bez surowych sekwencji ANSI w Chat. ANSI SGR wyłącznie w obsługującym je terminalu, z resetem po każdej linii; tekst bez sekwencji sterujących. Poziomy 0–4 i dowody zachowane; krytycznych błędów nie ukrywaj. Ten kontrakt ma pierwszeństwo przed historycznymi przykładami mieszającymi VERBOSE z wynikiem.


FAST-BOOT-V1 / LAZY-LOADING-V1: w bieżącym przebiegu sprawdź GitHub i autoryzowany zakres, odczytaj konkretne źródło i wykonaj pierwszą gotową jednostkę. Pozostałe integracje rozpoznawaj przy zależnej czynności (pełny audyt tylko gdy zlecony). Nie powtarzaj inicjalizacji bez zmiany warunków, nie pomijaj bramek. Przy nieznanym skutku zapisu uzgodnij go przed ponowieniem. Reguła ma pierwszeństwo przed historycznymi przykładami pełnego katalogu; szczegóły w host-execution-contract.md.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. CYCLIC-PASS-5-V1: jawne polecenie powtarzania pięciu przebiegów oznacza cykle po pięć przebiegów rozwojowych łącznie, nie pięć na wersję; bez jawnej liczby stosuj kanoniczny profil. Przy poleceniu powtarzania kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, jawny limit przebiegów i tryb powtarzania zgodny z CYCLIC-PASS-5-V1, bez zmiany pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.
