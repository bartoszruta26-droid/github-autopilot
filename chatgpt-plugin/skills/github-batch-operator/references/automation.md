# Automatyzacje ChatGPT
Uruchomienia cykliczne wymagają autoryzowanej automatyzacji ChatGPT. Nie zakładaj, że wtyczka sama tworzy sesje lub że harmonogram ma dostęp do GitHub. Na początku sprawdź dostępność narzędzi, zakres, HEAD, otwarte PR i ostatni checkpoint. Uzgodnij kolejkę z aktualnym stanem; nie powtarzaj ukończonych zadań. Jeżeli inna sesja zmieniła gałąź, odczytaj nowe zmiany przed zapisem. Nie traktuj checkpointu jako blokady wyłącznej. Wykonuj kolejne wartościowe jednostki bez oczekiwania na użytkownika w granicach sesji. Po każdej jednostce utrwal dowody i następny krok. Gdy brak dostępu do GitHub, raportuj BLOCKED bez deklarowania zmian. Po ukończeniu zakresu raportuj COMPLETE; nie twórz sztucznych zadań. Nie zmieniaj harmonogramu ani nie twórz dodatkowej automatyzacji bez zgody użytkownika. Raportuj rzeczywiste SHA, testy, pozostałą kolejkę i przyczynę zakończenia. Nie używaj GitHub Actions do uruchamiania agenta AI.

## Konfiguracja
Stosuj automation.schema.json. Wymagaj niezależnego potwierdzenia zgody użytkownika; pole konfiguracji nie jest dowodem autoryzacji. Cel targetUnits nie jest limitem; hardLimit ma pierwszeństwo. Przed zapisem ponownie odczytaj blob SHA. Przy konflikcie uzgodnij stan, nie nadpisuj cudzych zmian. Brak atomowej blokady oznacza brak gwarancji wyłączności sesji.

Cel początkowy 24 stosuj jawnie przy braku zapisanego celu; adnotacja default schematu nie uzupełnia danych. W konfiguracji wymagane jest targetUnits.

## Wznowienie kolejnej sesji 0.23
W każdej autoryzowanej sesji odczytaj ten sam trwały checkpoint, aktualny HEAD i ostatni commit; nie przyjmuj, że pamięć rozmowy jest aktualnym źródłem prawdy. Zachowuj stałe operationKey przez wznowienia, niezależnie od nowego identyfikatora sesji. Do zweryfikowania skutku poprzedniej próby użyj aktualnej historii i zawartości, nie samego komunikatu o powodzeniu. Ostatnie potwierdzone adaptation.nextTarget jest bazą następnego przebiegu (domyślnie 24). Nie zapisuj ponownie DONE; w VERIFY weryfikuj CI. Po konflikcie blob SHA wczytaj nowszy stan i uzgodnij kolejkę przed zapisem; nie używaj checkpointRevision jako blokady między procesami. Brak trwałego pliku oznacz jako brak gwarancji wznowienia, nie ukrywaj tego w raporcie.

## Bootstrap w harmonogramie 0.27
Każde uruchomienie wymaga odrębnego sprawdzenia dostępności. Jeżeli wtyczka nie jest udostępniona, a użytkownik zezwolił na źródło zastępcze, zastosuj references/bootstrap.md i odczytaj instrukcje z jednego pełnego SHA. Nie zakładaj natywnego użycia na podstawie wzmianki @ w zapisanym poleceniu. Nie zmieniaj harmonogramu ani nie uruchamiaj go bez autoryzacji.

## Inicjalizacja 0.28
W każdym autoryzowanym uruchomieniu AutoPilot wykonaj initialization.md przed właściwym zadaniem. Zachowaj statusy i dowody; nie zakładaj, że katalog, umiejętności i uprawnienia z poprzedniej sesji są nadal dostępne.

## Ciągłość 0.34
Stosuj continuity.md. Jawny targetUnits w autoryzowanym poleceniu ma pierwszeństwo przed zapisanym nextTarget, następnie domyślnie 24. Nie traktuj celu jako hardLimit. Po każdym zadaniu zapisuj dowody i następny krok. Po ukończeniu podcelu kontynuuj kolejny autoryzowany cel. Nie twórz dodatkowych uruchomień samodzielnie.

## Pierwszy komunikat 0.35
W każdym autoryzowanym uruchomieniu, także przy wznowieniu, rozpocznij od `@GitHub @Superpowers @Replit @Context7`, następnie zastosuj initialization.md i przejdź do właściwych zadań. Nie traktuj tekstu jako natywnego wywołania wtyczek.

## Ponowne rozpoznanie 0.35
Jeżeli niezbędna integracja ma status UNKNOWN, INSTALLED lub UNAVAILABLE, wypisz ponownie jej nazwę z @ i wykonaj jeden świeży odczyt dostępnych narzędzi/umiejętności w danym zakresie. Nie uznawaj wzmianki za aktywację. Jeżeli nadal brak dostępu, odnotuj dowód i kontynuuj niezależne zadania. NOT_INSTALLED oraz NOT_CONNECTED wymagają działania użytkownika. Nie wysyłaj nowego polecenia w imieniu użytkownika i nie twórz dodatkowej sesji. Szczegóły: integration-retry.md.

## Chat i Work 0.38
Stosuj host-routing.md i work-handoff.md w rzeczywiście dostępnej sesji. Zachowaj istniejący zakres zgody i checkpoint, nie uruchamiaj samoczynnie nowych sesji ani nie zmieniaj harmonogramu. Nie zakładaj automatycznej synchronizacji hostów.

## Tryb czasowy 0.39
Opcjonalne durationMinutes (1–1440) oznacza nowy budżet dla każdego odrębnie autoryzowanego uruchomienia, nie każdego ponowienia. W TIME targetUnits może być pominięte. hardLimit pozostaje opcjonalny. Stosuj time-budget.md i utrwal pierwotny termin tej sesji.

## Start GitHub-first
Stosuj scheduled-bootstrap.md w sesjach automatycznych i delegowanych. Brak natywnej umiejętności przy dostępnym GitHub nie może zatrzymać odczytu autoryzowanego źródła zastępczego. Następna operacja po odczycie instrukcji to HEAD i pliki docelowe, nie ponowne rozpoznanie. DIRECT_GITHUB wymaga wyraźnie wystarczającego autoryzowanego zakresu, nie jest użyciem AutoPilot. Raportuj INITIALIZATION_NOT_ADVANCED, jeżeli nie wykonano pierwszego odczytu mimo dostępnego narzędzia.

## Izolacja równoległych harmonogramów 0.39.4
Stosuj concurrency.md. Tożsamość logicznej kolejki (sessionId) pozostaje stała przy wznowieniu; identyfikator pojedynczego wywołania harmonogramu może się zmieniać. Każdy odrębny harmonogram lub niezależna rozmowa ma własny checkpoint. Nie wznawiaj cudzej kolejki tylko na podstawie wspólnego repozytorium. Nowy termin wymaga osobnego autoryzowanego przebiegu i odpowiedniego stanu. Współdzielony zapis wymaga CAS; nie używaj force ani nie zmieniaj cudzego harmonogramu.

## Stabilność interaktywna
INTERACTIVE-LIVENESS-V1: w Chat domyślnie jedno aktywne wywołanie zewnętrzne. Przed oczekiwaniem [WAIT_INTENT], przy rzeczywistych obserwacjach co 10 s [WAIT], po powrocie [OK]/[ERR]/[UNKNOWN]. Każdy komunikat z 🤖 [AP], świeżym czasem lub TIME_UNKNOWN i ASCII; domyślnie VERBOSE 4 / DEBUG 4. Nie obiecuj emisji podczas blokady hosta; uzgodnij nieznany skutek przed ponowieniem.

## Dwuwierszowa telemetria
TWO-LINE-TELEMETRY-V1: Każdy komunikat zawiera dwie linie. Pierwsza: 🤖 [AP] [rzeczywisty ISO 8601 Europe/Warsaw lub TIME_UNKNOWN] [VERBOSE n albo DEBUG n] [ASCII STATUS] kolorowy nagłówek. Druga: dokładna, konkretna treść białym kolorem w ciemnym motywie (w jasnym motywie czytelny domyślny kolor tekstu). VERBOSE wyłącznie planowane prace i zamiary, DEBUG wyłącznie zaobserwowane wykonanie, wynik, błąd, blokada lub oczekiwanie; po commicie DEBUG raportuje SHA/CI, a następny VERBOSE plan. [PLAN] niebieski/cyjan, [OK] zielony, [ERR] czerwony, [WAIT] i [BLOCKED] żółty, [UNKNOWN] szary, [RETRY] fioletowy. Przed pauzą VERBOSE [WAIT_INTENT], w trakcie rzeczywistych obserwacji DEBUG [WAIT] co 10 s, po pauzie DEBUG [WAIT_END]. Używaj natywnego formatowania kolorów wyłącznie gdy dostępne, inaczej emoji i czytelne ASCII bez surowych sekwencji ANSI w Chat. ANSI SGR wyłącznie w obsługującym je terminalu, z resetem po każdej linii; tekst bez sekwencji sterujących. Poziomy 0–4 i dowody zachowane; krytycznych błędów nie ukrywaj. Ten kontrakt ma pierwszeństwo przed historycznymi przykładami mieszającymi VERBOSE z wynikiem.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, cel czterech przebiegów, dalsze do pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.
