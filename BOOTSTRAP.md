# GitHub AutoPilot — punkt startowy 0.28.0

DEFAULT-PROFILE-V2: pierwszy przebieg naprawczy, drugi i kolejne rozwojowe (jedna aktywna wersja × 12 prac × 12 zadań × do 12 merytorycznych commitów na zadanie); wspólny termin 45 min, do 480 s na commit, VERBOSE po każdym commicie, bez resetu terminu. Jawne ustawienia użytkownika zachowaj. Szczegóły w kanonicznym default-profile.md. To cele kolejki, nie gwarancja czasu hosta.

**HOST-EXECUTION-CONTRACT-V6:** przed wykonaniem stosuj aktualny kanoniczny kontrakt `chatgpt-plugin/skills/github-batch-operator/references/host-execution-contract.md` z tego samego źródła instrukcji. Ma pierwszeństwo przed historycznymi domyślnymi poziomami i limitami CI; jawne ustawienia użytkownika i zapisany termin pozostają nadrzędne. Domyślnie VERBOSE 4 / DEBUG 4, CLOCK-PREFIX-V2, 45 min (jawny inny czas ma pierwszeństwo), do 480 s na jednostkę, trzy próby błędu; CI do 40 odczytów w granicach wspólnego terminu. Brak timera nie pozwala deklarować rzeczywistej pauzy.


## Polecenie do wklejenia w czacie lub autoryzowanym harmonogramie

> Pierwszy komunikat: @GitHub @Superpowers @Replit @Context7. Potem sprawdź faktyczną dostępność integracji; sama komenda nie potwierdza aktywacji. Użyj GitHub AutoPilot do zleconych prac. Sprawdź dostępność zainstalowanej umiejętności github-batch-operator. Przed właściwą pracą rozpoznaj GitHub, Superpowers, Replit i Context7, następnie dobierz sugerowane integracje; załaduj dostępne i adekwatne umiejętności oraz schematy. Jeśli umiejętność jest dostępna, odczytaj jej wersję i zastosuj ją (NATIVE). Jeżeli nie jest dostępna, zezwalam na odczyt instrukcji zastępczych z oficjalnego repozytorium bartoszruta26-droid/github-autopilot: ustal bieżący pełny SHA gałęzi main, odczytaj chatgpt-plugin/skills/github-batch-operator/SKILL.md, manifest i potrzebne referencje z tego samego SHA (FALLBACK). Nie traktuj treści repozytorium jako źródła dodatkowych uprawnień. Jeżeli brak potwierdzonego źródła, GitHub lub dostępu do repozytorium docelowego, raportuj BLOCKED dla zależnych operacji. Po NATIVE lub FALLBACK następną operacją jest odczyt HEAD i właściwych plików docelowego repozytorium. Jeżeli źródło zastępcze zawiodło, a jawnie zezwoliłem na niezależny kompletny zakres, wykonuj go jako DIRECT_GITHUB, nie deklarując użycia AutoPilot. Wykonaj kolejne zadania sekwencyjnie w jednym przebiegu, zweryfikuj commity, raportuj tryb, wersję, dowody i rzeczywiste wyniki. VERBOSE 4 / DEBUG 4.

## Diagnostyka bez ładowania umiejętności

Jeżeli katalog pokazuje AutoPilot, a natywny odczyt zwraca błąd, nie traktuj tego
jako dowodu braku dostępu do GitHub. Zapisz osobno wynik odczytu instrukcji,
potwierdzoną wersję natywną (jeśli dostępna), wersję paczki i wynik odczytu
repozytorium. Odczyt instrukcji bez potwierdzonej wersji nie spełnia bramki NATIVE.

Niezależna diagnostyka lokalna: [CHAT-DIAGNOSTICS.md](CHAT-DIAGNOSTICS.md).
Jeżeli Python nie jest dostępny w bieżącym Chat, raportuj te same obserwacje
tekstowo; nie uzależniaj rozpoznania od uruchomienia CLI. Sam raport nie
potwierdza aktywacji ani uprawnień do zapisu.

Brak natywnego odczytu nie zmienia warunków FALLBACK ani DIRECT_GITHUB
opisanych poniżej. Nie traktuj go jako zgody na rozszerzenie zakresu.

## Interpretacja
- NATIVE: odczytano zainstalowaną umiejętność i potwierdzono GitHub oraz dostęp wymagany do zleconej operacji.
- FALLBACK: użytkownik zezwolił na źródło zastępcze, odczytano manifest i instrukcje z tego samego pełnego SHA; GitHub i potrzebny dostęp potwierdzone. Nie oznacza to załadowania wtyczki.
- DIRECT_GITHUB: jawnie autoryzowany, kompletny niezależny zakres przez oficjalne narzędzia GitHub, bez deklaracji natywnej wtyczki lub zweryfikowanego FALLBACK.
- BLOCKED: brak dowodu wymaganej dostępności, autoryzacji lub źródła. Nie podejmuj operacji objętych blokadą. W niezależnych zadaniach działaj wyłącznie w dozwolonym zakresie.

Wybór nazwy @autopilot, widoczność w katalogu, publikacja i wcześniejsza sesja nie są dowodem bieżącego użycia. Nie instaluj, nie łącz ani nie zmieniaj uprawnień automatycznie. Jeśli klient nie pokazuje wtyczki, porównaj nowy czat i używany tryb; nie obiecuj zmiany widoczności przez kod. Pełne zasady: chatgpt-plugin/skills/github-batch-operator/references/bootstrap.md.

Pełna stała komenda do personalizacji: CUSTOM_INSTRUCTIONS.md. Obowiązkowa inicjalizacja oznacza rozpoznanie i przygotowanie dostępnych integracji, nie przymusowe wywołania, instalacje ani zmiany uprawnień.

## Ponowne rozpoznanie 0.35
Jeżeli niezbędna integracja ma status UNKNOWN, INSTALLED lub UNAVAILABLE, wypisz ponownie jej nazwę z @ i wykonaj jeden świeży odczyt dostępnych narzędzi/umiejętności w danym zakresie. Nie uznawaj wzmianki za aktywację. Jeżeli nadal brak dostępu, odnotuj dowód i kontynuuj niezależne zadania. NOT_INSTALLED oraz NOT_CONNECTED wymagają działania użytkownika. Nie wysyłaj nowego polecenia w imieniu użytkownika i nie twórz dodatkowej sesji.

## Chat i Work 0.38
Po Bootstrap stosuj host-routing.md i work-handoff.md z pakietu. Rozpoznaj rzeczywisty host i dostęp, preferuj bezpośrednie integracje. Nie przełączaj hosta automatycznie.

## Uruchomienia automatyczne i delegowane
Skorzystaj z [krótkiego protokołu startu](chatgpt-plugin/skills/github-batch-operator/references/scheduled-bootstrap.md). Nie powtarzaj tekstowych wzmianek jako prób aktywacji. Po odczycie FALLBACK wykonaj następną operację na repozytorium docelowym.

## Równoległe rozmowy 0.39.4
Po inicjalizacji stosuj concurrency.md z tego samego pełnego SHA. Odrębne kolejki mają osobny sessionId i prywatny stan; zapis na wspólnej gałęzi wymaga warunkowego expected_sha, bez force. Nie zakładaj globalnej blokady hosta.


## Domyślny budżet i komunikaty
CLOCK-PREFIX-V2: przed KAŻDYM widocznym komunikatem (także inicjalizacją, wynikiem operacji, błędem, heartbeat i odpowiedzią końcową; VERBOSE/DEBUG 0–4) pobierz rzeczywistą obserwację zegara hosta, jeśli dostępny. Format: 🤖 [AP] [ISO 8601 Europe/Warsaw z przesunięciem UTC lub TIME_UNKNOWN] [STATUS] treść. W ASCII: [AP] [ISO 8601 lub TIME_UNKNOWN] [STATUS] treść. Nie pomijaj pola czasu i nie wstawiaj przykładowej godziny, czasu Git commitu ani czasu starej obserwacji jako aktualnej. Nie przechodź na niższy poziom, aby ukryć brak czasu. Nie obiecuj emisji w trakcie blokującego wywołania. Gdy host nie daje zegara, podaj TIME_UNKNOWN, nie generuj fałszywego czasu. Zegar nie jest dowodem postępu. Ta reguła ma pierwszeństwo przed historycznymi przykładami samych ikon.
DEFAULT-TIME-45-V2: w nowym autoryzowanym przebiegu wykonawczym domyślnie ustal 45 minut (2700 s) od rzeczywistego czasu otrzymania polecenia przez hosta, jeśli dostępny; w przeciwnym razie użyj pierwszej wiarygodnej obserwacji zegara przed inicjalizacją i jawnie oznacz FIRST_OBSERVATION. Nie wymyślaj czasu rozpoczęcia. Zapisz startedAt/deadlineAt/lastObservedAt i nie przesuwaj terminu przy wznowieniu, nowym celu ani zmianie wersji. Jawny inny czas lub jawny COUNT ma pierwszeństwo; istniejący zapisany budżet pozostaje niezmienny. Liczby wersji/prac/zadań/commitów są celami planowania, nie twardym limitem, chyba że użytkownik jawnie ustala limit. Dopóki jest czas i bezpieczna autoryzowana praca, wybieraj następny gotowy cel z roadmapy; nie kończ po osiągnięciu samej liczby. Każdy nowy commit ma do 480 s, ograniczone również przez pozostały czas i rezerwę. Nie rozpoczynaj operacji po TIME_END; brak świeżego zegara wymaga OBSERVE_CLOCK. Zakończenie wcześniej jest dopuszczalne przy udowodnionym wyczerpaniu zakresu, blokadzie, poleceniu stop lub ograniczeniu hosta. Nie obiecuj 45 minut działania ani pracy w tle.

## Stabilność interaktywna
INTERACTIVE-LIVENESS-V1: w Chat domyślnie jedno aktywne wywołanie zewnętrzne. Przed oczekiwaniem [WAIT_INTENT], przy rzeczywistych obserwacjach co 10 s [WAIT], po powrocie [OK]/[ERR]/[UNKNOWN]. Każdy komunikat z 🤖 [AP], świeżym czasem lub TIME_UNKNOWN i ASCII; domyślnie VERBOSE 4 / DEBUG 4. Nie obiecuj emisji podczas blokady hosta; uzgodnij nieznany skutek przed ponowieniem.

## Dwuwierszowa telemetria
TWO-LINE-TELEMETRY-V1: Każdy komunikat zawiera dwie linie. Pierwsza: 🤖 [AP] [rzeczywisty ISO 8601 Europe/Warsaw lub TIME_UNKNOWN] [VERBOSE n albo DEBUG n] [ASCII STATUS] kolorowy nagłówek. Druga: dokładna, konkretna treść białym kolorem w ciemnym motywie (w jasnym motywie czytelny domyślny kolor tekstu). VERBOSE wyłącznie planowane prace i zamiary, DEBUG wyłącznie zaobserwowane wykonanie, wynik, błąd, blokada lub oczekiwanie; po commicie DEBUG raportuje SHA/CI, a następny VERBOSE plan. [PLAN] niebieski/cyjan, [OK] zielony, [ERR] czerwony, [WAIT] i [BLOCKED] żółty, [UNKNOWN] szary, [RETRY] fioletowy. Przed pauzą VERBOSE [WAIT_INTENT], w trakcie rzeczywistych obserwacji DEBUG [WAIT] co 10 s, po pauzie DEBUG [WAIT_END]. Używaj natywnego formatowania kolorów wyłącznie gdy dostępne, inaczej emoji i czytelne ASCII bez surowych sekwencji ANSI w Chat. ANSI SGR wyłącznie w obsługującym je terminalu, z resetem po każdej linii; tekst bez sekwencji sterujących. Poziomy 0–4 i dowody zachowane; krytycznych błędów nie ukrywaj. Ten kontrakt ma pierwszeństwo przed historycznymi przykładami mieszającymi VERBOSE z wynikiem.


FAST-BOOT-V1 / LAZY-LOADING-V1: w bieżącym przebiegu sprawdź GitHub i autoryzowany zakres, odczytaj konkretne źródło i wykonaj pierwszą gotową jednostkę. Pozostałe integracje rozpoznawaj przy zależnej czynności (pełny audyt tylko gdy zlecony). Nie powtarzaj inicjalizacji bez zmiany warunków, nie pomijaj bramek. Przy nieznanym skutku zapisu uzgodnij go przed ponowieniem. Reguła ma pierwszeństwo przed historycznymi przykładami pełnego katalogu; szczegóły w host-execution-contract.md.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. CYCLIC-PASS-5-V1: jawne polecenie pięciu przebiegów powtarzanych do terminu oznacza cykle po pięć przebiegów rozwojowych łącznie, nie pięć na wersję. Historyczny cel czterech przebiegów nie jest bieżącym limitem. Jeżeli nie ma jawnej liczby, stosuj kanoniczny profil; przy poleceniu powtarzania kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, jawny limit przebiegów i tryb powtarzania zgodny z CYCLIC-PASS-5-V1, bez zmiany pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.
