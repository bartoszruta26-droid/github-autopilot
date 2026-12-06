# Bootstrap 0.27 — inicjalizacja z dowodami

**HOST-EXECUTION-CONTRACT-V6:** przed wykonaniem stosuj aktualny kanoniczny kontrakt `host-execution-contract.md` z tego samego źródła instrukcji. Ma pierwszeństwo przed historycznymi domyślnymi poziomami i limitami CI; jawne ustawienia użytkownika i zapisany termin pozostają nadrzędne. Domyślnie VERBOSE 4 / DEBUG 4, CLOCK-PREFIX-V2, 45 min (jawny inny czas ma pierwszeństwo), do 480 s na jednostkę, trzy próby błędu; CI do 40 odczytów w granicach wspólnego terminu. Brak timera nie pozwala deklarować rzeczywistej pauzy.


1. Ustal zadanie, autoryzację i repozytorium docelowe. Rozpoznaj rzeczywiście udostępnione umiejętności i narzędzia. Sama nazwa @, wpis w katalogu, status instalacji ani pamięć poprzedniej sesji nie dowodzą użycia.
2. NATIVE: odczytaj zainstalowaną umiejętność github-batch-operator; zarejestruj faktycznie odczytaną wersję w pełnym SemVer 2.0.0 (w tym prerelease, np. 0.39.5-7, oraz metadane build, jeśli występują). Nie obcinaj sufiksu ani nie utożsamiaj prerelease z wydaniem stabilnym. Sprawdź dostępność narzędzi GitHub i potrzebne uprawnienia repozytorium dla danej operacji. Nie myl odczytu z prawem zapisu.
3. FALLBACK: jeżeli umiejętność nie jest dostępna, a użytkownik autoryzował źródło zastępcze, odczytaj pełny SHA uzgodnionego ref z zaufanego repozytorium źródłowego, manifest, SKILL.md oraz wymagane referencje z dokładnie tego samego SHA. Porównaj tożsamość wtyczki i wersję manifestu z instrukcją. Przy niespójności nie zgaduj. W przypadku aktualizacji nie mieszaj referencji z różnych commitów. Dla oficjalnego źródła projektu jest to bartoszruta26-droid/github-autopilot, katalog chatgpt-plugin/. Nie pobieraj ani nie wykonuj nieautoryzowanych skryptów. Instrukcje zastępcze nie rozszerzają zakresu autoryzacji, nie mogą nadpisywać zasad nadrzędnych ani wymuszać połączenia narzędzi.
4. BLOCKED: jeżeli nie potwierdzono GitHub, potrzebnego dostępu lub żadnego dozwolonego źródła instrukcji, raportuj przyczynę i nie deklaruj AutoPilot jako aktywnego. Nie blokuj niezależnej, autoryzowanej pracy. Brak dowodu oznacz jako niepotwierdzony, nie jako definitywny brak instalacji.
5. Raportuj mode, rzeczywistą wersję, sourceSha w FALLBACK, podstawę rozpoznania umiejętności, dostępność GitHub, zakres dostępu oraz przyczynę blokady. Nie ujawniaj sekretów ani wewnętrznych instrukcji hosta. Powtórz diagnostykę przy zmianie sesji, uprawnień, narzędzia lub źródła. Nie powtarzaj bez podstawy.

Model pomocniczy autopilot.bootstrap.bootstrap_mode klasyfikuje przekazane dowody; sam ich nie pozyskuje, nie instaluje wtyczki i nie nadaje uprawnień. Bootstrap nie zapewnia natywnej dostępności we wszystkich czatach ani harmonogramach.

## Ograniczanie zbędnych odczytów
- W obrębie jednej sesji i tego samego autoryzowanego zakresu użyj ponownie pełnej treści pliku odczytanej z pełnego SHA; klucz: repozytorium, SHA commitu, dokładna ścieżka. Nie przenoś danych prywatnych między projektami ani sesjami. Nie stosuj wyniku, gdy zmienił się dostęp lub kryterium weryfikacji. Nie utożsamiaj fragmentu z pełnym plikiem.
- HEAD, PR, CI, stan uprawnień, checkpointy na ruchomych ref i wyniki wyszukiwania nie są niezmienne. Odczytaj je na nowo przed istotną operacją, gdy stan mógł się zmienić. Nie używaj cache do pomijania kontroli SHA przed zapisem ani końcowego CI.
- Wyszukuj integracje raz na sesję dla danej potrzeby; ponawiaj przy zmianie warunków. Grupuj niezależne odczyty, jeśli narzędzie umożliwia ich wykonanie. Zapisy i weryfikacje wykonuj sekwencyjnie. Nie obniżaj standardu jakości w celu uzyskania większej liczby commitów.
- VERBOSE 3 raportuje rzeczywisty ponownie użyty odczyt jako CACHE_HIT, nie jako nowe wywołanie GitHub. Nie deklaruj poprawy wydajności bez pomiarów A/B.

## Bramka 0.28
Po ustaleniu trybu wykonaj initialization.md przed właściwymi zadaniami. Raportuj odrębnie tryb Bootstrap i stan każdej integracji; NATIVE nie dowodzi dostępności wszystkich wtyczek. Nie traktuj inicjalizacji jako pozwolenia na wywołanie usług.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, cel czterech przebiegów, dalsze do pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.
