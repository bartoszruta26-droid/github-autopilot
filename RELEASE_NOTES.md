# Autopilot 0.43.16

Diagnostyka wersji katalogu, jedno ponowne wykrycie instalacji i osobny wynik WORK_FALLBACK.

# Autopilot 0.43.15

Profil Astra w Chat i Work, diagnostyka możliwości sesji oraz dobór narzędzi według zadania.

# Autopilot 0.43.14

Chat i Work obsługują diagnozę 4/5, korekty AUTO, wybór projektu, raport różnic, kontrolę APK i porównanie przebiegów.

# Autopilot 0.43.13

Adaptive continuation in Chat and Work, bounded CI waits and duplicate-safe progress updates in the active turn.

# Autopilot 0.43.12

Rebuild after merge with the current integration retry guidance and Chat diagnostics.

# Autopilot 0.43.11 — Chat instruction loading

Read-only startup check, ordered resource loading and markers for truncated instructions.

# Autopilot 0.43.10 — release verification

Check the candidate on pull_request and the exact merged commit on push to main. Run the compatibility guard only from the reviewed base.

# Autopilot 0.43.9 — restore early host contract discovery

# Autopilot 0.43.8 — pause and resume

Pause between verified repetitions on request or after K results. Preserve deadline, command binding and completed work. Status reports pending and acknowledged pauses.

# Autopilot 0.43.7

Restore the Autopilot display name and preserve the existing plugin identity and repeat commands.

# GitHub AutoPilot 0.43.6 — Repeat N

Explicit command count in Chat and Work. Linux --repeat with checkpoint, exact argument handling and stop on failure.

# GitHub AutoPilot 0.43.5 — Chat and Work

Enable AUTO ×3 in either current session. Preserve GitHub authorization, write verification and limits. No cross-session delegation.

# GitHub AutoPilot 0.43.3-6.29 — AUTO ×3

Three sequential Chat phases, incremental audit, bounded recovery and compact reporting. Separate Linux plan runner with durable state and isolated task scheduling. See AUTO_X3.md. Native activation requires host validation.

# GitHub AutoPilot 0.43.3-6.28 — complete scaffold audit

- Validate complete Chat-only skill packages after adding their canonical policy reference and metadata; retain standalone document validation.
- Regression tests cover canonical and missing references. Native host activation requires separate evidence.

# GitHub AutoPilot 0.43.3-6.19 — naprawa metadanych startowych

- Skrócono opis i polecenia startowe w obu manifestach, zachowując pełny historyczny profil i opis w referencjach.
- Migracja #515 i #516 przeszła CI; działanie uruchamiania na hoście oraz prywatna publikacja wymagają oddzielnej weryfikacji.

# GitHub AutoPilot 0.43.3-6.14

Przy przekazaniu zadania z identyfikatorem sesji między Chat i Work sprawdź niezależnie bieżący zakres. Uzgodnij brak lub rozbieżność przed uruchomieniem pracy i przed przyjęciem potwierdzenia.

# GitHub AutoPilot 0.43.3-6.13

Weryfikacja ma widoczny początek i wynik. Przy dłuższym oczekiwaniu raport podaje ostatnią obserwację i kolejny krok. Sprawdzenie dostarczania komunikatów w działającej sesji ChatGPT pozostaje otwarte.

# GitHub AutoPilot 0.43.3-6.12

Przy starcie sprawdź integracje potrzebne do bieżącego zadania. Pełny katalog odczytaj na żądanie audytu lub gdy nie uda się odnaleźć wymaganej operacji. Po przebiegu naprawczym kontynuuj najwcześniejszą niedokończoną wersję roadmapy.

# GitHub AutoPilot 0.43.3-6.11 — zintegrowany kandydat prywatny

- PR #315–325, integracja #326: pięcioprzebiegowy profil, 45 min, 12 × 12 × 12 i zachowanie pierwotnego terminu.
- AP-169/170/171/172: kolejność wymaganych odczytów, ponowna kontrola cache, izolacja odroczonych integracji i dokładna integralność checkpointu.
- AP-173/177/182/183: niezależne zadania, limit 480 s i jawne niższe limity, prawidłowe pomiary pierwszej lokalnej emisji oraz wyjścia przed zadaniem.
- Zintegrowane źródło 968779db7c47644bc659183b419c158baf13d84c; 2355 testów w PR #326, BWE i CI-WAIT zaliczone. Nowy numer wymaga własnego CI i potwierdzenia aktualizacji. Nie jest dowodem akceptacji hosta ani publicznej publikacji.

# GitHub AutoPilot 0.43.3-6.8 — SINGLE-VERSION-V1 / COMMIT-12-V1

SINGLE-VERSION-V1 / COMMIT-12-V1: jedna aktywna wersja po 12 prac po 12 zadań, do 12 merytorycznych commitów na zadanie w każdym przebiegu. Po wyczerpaniu okna kontynuuj tę samą wersję; kolejną wybierz wyłącznie po potwierdzonym DONE wszystkich prac wcześniejszej wersji. Cel czterech przebiegów, dalsze do pierwotnego terminu 45 minut, 480 sekund na commit, VERBOSE 4 / DEBUG 4. Zachowuj jawne limity i wcześniej zapisane okna.

- Unified selector, local CLI, profile persistence, package defaults and regression coverage. Existing windows remain immutable.

# GitHub AutoPilot 0.43.3-6.7 — DEFAULT-TIME-45-V2 / COMMIT-480-V1

DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie 4 kolejne wersje × 12 prac × 12 zadań × do 8 commitów w pierwszym przebiegu rozwojowym i do 12 w kolejnych. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.

- Ujednolicono lokalne limity, CLI, zegar, testy i instrukcje. Zachowano wcześniejszy kandydat 0.43.3-6.6 oraz jego historię.

# GitHub AutoPilot 0.43.3-6.6 — prywatny kandydat CLOCK-SOURCE-V3 / DURABLE-WATCHDOG-TICK-V2

- AP-173/176: zaobserwowany UTC jako fallback wyświetlania, rzeczywiste zegary i diagnostyka monotoniczna lokalnego procesu; I/O nie jest dowodem postępu merytorycznego.
- AP-175/180/181: trwałe obserwacje Watchdoga w WorkStore, pierwotny budżet, zachowanie znanego embargo po nieznanej blokadzie, autoryzowany pojedynczy odczyt istniejącego Work po ponownej bramce czasu. Nie uruchamia automatycznie nowego Work.
- AP-177/178: dokładny zbiór nowych DONE i zakaz fałszywego COMPLETE. Testy regresji oraz zachowanie bramek wydania.
- Kandydat źródłowy, wymaga exact-head CI i osobnych dowodów rzeczywistego hosta.

# GitHub AutoPilot 0.43.3-6.5 — prywatny kandydat PAUSE-HEARTBEAT-10-V1

- Oczekiwanie CI: prawdziwe obserwacje co 10 s, osobny zamiar pauzy i koniec, bez skrócenia Retry-After. Lokalny proces: domyślny odstęp obserwacji 10 s.
- Reentry dodatkowo uzgadnia odczytaną historię zadań, okien i Retry-After oraz sprawdza każdą deklarację ukończenia względem nowego DONE. Testy regresji obejmują fałszywy receipt oraz stałe 45 min w kolejnych partiach.
- Zachowano pierwotny deadline i istniejące COMMAND-REENTRY-V1; 45 minut to jawny budżet konkretnej komendy, nie gwarancja hosta. Brak rekurencyjnego tworzenia czatów lub omijania limitów.
- Kandydat źródłowy, wymaga exact-head CI i odrębnej weryfikacji wydania.

# GitHub AutoPilot 0.43.3-6.4 — prywatny kandydat DURABLE-RECOVERY-V4

- AP-134/135/136/137: #276, #277, #278, #279, #280, #284 — trwały znacznik końca, prywatny zakres CI, zachowanie opóźnień i limitów na granicach kalendarza, trzy próby naprawy, poprawna reprezentacja UTC przy braku lokalnej strefy.
- AP-140/142/143/144/148: #281, #282, #283, #285 — ochrona kontraktu ponawiania, dokładna wersja dowodów hosta, klasyfikacja trzech drzew i test rzeczywistych lokalnych drzew Git.
- Zintegrowana podstawa `3f66cca37f2edf1a220f8877622ab91e0b8626c7`; wszystkie wymienione PR scalone po pozytywnych exact-head kontrolach. Zachować nowe CI kandydata, weryfikację pakietu i osobne dowody hosta. Nie oznacza pełnej akceptacji 0.43.4–0.43.7 ani nowej publikacji.

# GitHub AutoPilot 0.43.3-6.3 — prywatny kandydat COMMAND-REENTRY-V1

- PR #264: świeża obserwacja zegara na początku lokalnego CLI i przy ponawianiu partii, jawna opcja --repeat-until-deadline; zachowanie oryginalnego budżetu, checkpointu, parametrów i niezależnej akceptacji. Testy braku zegara, regresji czasu, upływu terminu i pętli bez postępu.
- Instrukcje hosta nie tworzą nowego czatu, harmonogramu ani dodatkowego budżetu; pełna ewaluacja hosta pozostaje otwarta.
- Poprzedni prywatny pakiet 0.43.3-6.2 opublikowany i odczytany przez Plugin Creator; 77 plików, 26 umiejętności, źródło 728d161751cc026dae38d5d3a801f0df51e82d53, CI 47618987071. Zachowano wszystkie historyczne bramki wydania.

# GitHub AutoPilot 0.43.3-6.2 — prywatny kandydat integracyjny

- Synchronizacja z odczytanym prywatnym wydaniem 0.43.3-6.1: zachowano oryginalną umiejętność queue-liveness-repair, tożsamość wtyczki, interfejs i domyślne polecenia.
- Odzyskane instrukcje APAPP/1, diagnostyka koordynatora, zachowanie strumienia pliku i trwałe Retry-After (#259/#260). Zachowano poprawki walidacji benchmarków i testów natywnych (#254–#258, #261).
- Kandydat źródłowy, nie dowód publikacji ani pełnej akceptacji hosta. Historyczne PR #149, #124 i #86 nadal wymagają końcowego uzgodnienia.

# GitHub AutoPilot 0.43.3-6 — prywatny kandydat naprawczy

- LIVENESS-CONTINUITY-V3: FINAL-GATE, MICRO-BATCH, AUTO-RECOVERY, ADAPTIVE-REASONING. Jawny lokalny CLI pętli profilu z odrębnym weryfikatorem, dokładnym powiązaniem receipt i wspólnym terminem.
- AP-182/183: wybór izolowanej jednostki podczas oczekiwania na CI i lokalny monotoniczny profiler z p50/p95. Brak zdalnego samoczynnego wykonawcy i pomiarów opóźnień ChatGPT.
- Pełna akceptacja AP pozostaje otwarta, wydanie jest kandydatem; nie obniża obowiązkowych bramek.

# GitHub AutoPilot 0.43.3-5 — prywatny kandydat naprawczy

- LIVENESS-RECOVERY-V2: AP-172/174/175/176 — kompaktowy prywatny widok checkpointu, kanoniczna decyzja retry, circuit breaker i rzeczywiste obserwacje lokalnego procesu.
- Odzyskano PR #191–193 przez #198: AP-133/134, AP-139, AP-140. Lokalna pętla profilu wymaga niezależnego potwierdzenia kryteriów; nie ma automatycznego transportu ChatGPT.
- AP-177/178/180/181: częściowe implementacje lokalne; nie zamknięto pełnej akceptacji. Brak dowodu poprawy opóźnień hosta, niezależnego timera ani pracy w tle.

# GitHub AutoPilot 0.43.3-4 — prywatny kandydat naprawczy

- FAST-BOOT-V1 / LAZY-LOADING-V1: wymagany GitHub i zakres, jedna konkretna operacja, opcjonalne integracje dopiero według potrzeby; zgodność z pełnym audytem.
- AP-170/AP-173: cache zweryfikowanych źródeł oraz obserwacyjne progi bez nieuzasadnionego retry.
- To kandydat: pełne AP-169–172 i testy rzeczywistego hosta nadal otwarte; nie deklaruje niezależnego timera, poprawy opóźnień ani publikacji.

# GitHub AutoPilot 0.43.3-3 — prywatny kandydat naprawczy

- TWO-LINE-TELEMETRY-V1: Każdy komunikat zawiera dwie linie. Pierwsza: 🤖 [AP] [rzeczywisty ISO 8601 Europe/Warsaw lub TIME_UNKNOWN] [VERBOSE n albo DEBUG n] [ASCII STATUS] kolorowy nagłówek. Druga: dokładna, konkretna treść białym kolorem w ciemnym motywie (w jasnym motywie czytelny domyślny kolor tekstu). VERBOSE wyłącznie planowane prace i zamiary, DEBUG wyłącznie zaobserwowane wykonanie, wynik, błąd, blokada lub oczekiwanie; po commicie DEBUG raportuje SHA/CI, a następny VERBOSE plan. [PLAN] niebieski/cyjan, [OK] zielony, [ERR] czerwony, [WAIT] i [BLOCKED] żółty, [UNKNOWN] szary, [RETRY] fioletowy. Przed pauzą VERBOSE [WAIT_INTENT], w trakcie rzeczywistych obserwacji DEBUG [WAIT] co 60 s, po pauzie DEBUG [WAIT_END]. Używaj natywnego formatowania kolorów wyłącznie gdy dostępne, inaczej emoji i czytelne ASCII bez surowych sekwencji ANSI w Chat. ANSI SGR wyłącznie w obsługującym je terminalu, z resetem po każdej linii; tekst bez sekwencji sterujących. Poziomy 0–4 i dowody zachowane; krytycznych błędów nie ukrywaj. Ten kontrakt ma pierwszeństwo przed historycznymi przykładami mieszającymi VERBOSE z wynikiem.
- Dwuwierszowy lokalny renderer oraz testy regresji. Akceptacja kolorów w aplikacji ChatGPT zależy od hosta.

# GitHub AutoPilot 0.43.3-2 — prywatny kandydat naprawczy

- INTERACTIVE-LIVENESS-V1: w Chat domyślnie jedno aktywne wywołanie zewnętrzne. Przed oczekiwaniem [WAIT_INTENT], przy rzeczywistych obserwacjach co 60 s [WAIT], po powrocie [OK]/[ERR]/[UNKNOWN]. Każdy komunikat z 🤖 [AP], świeżym czasem lub TIME_UNKNOWN i ASCII; domyślnie VERBOSE 4 / DEBUG 4. Nie obiecuj emisji podczas blokady hosta; uzgodnij nieznany skutek przed ponowieniem. 
- Lokalne pauzy CI z obserwacjami co 60 s i wypisywaniem na stderr; nie odpytywać dostawcy przed Retry-After. Zachowano budżet, checkpoint i dotychczasowe bramki wydania.
- Akceptacja zachowania aplikacji ChatGPT wymaga osobnego testu hosta.

# GitHub AutoPilot 0.43.3-1 — prywatny kandydat rozwojowy

- DEFAULT-PROFILE-V2: pierwszy przebieg naprawczy, kolejne rozwojowe 4 × 12 × 12 × do 8; wspólny budżet 32 min, 180 s na commit, VERBOSE po każdym commicie.
- HOST-EXECUTION-CONTRACT-V6: wspólne instrukcje dla Chat, Work i harmonogramów, migracja V2/V3 bez zmiany zakresu, domyślne 40 odczytów CI i maksymalnie 35 min w granicach pierwotnego terminu, trzy próby przejściowego błędu, odrębne błędy checkpointu.
- Zintegrowane kandydaty PR #183 i #184: lokalny runner, ograniczony transport gh GET, odczyt GitHub Actions, uwierzytelniony smoke, dowody natywne PGO/LTO, archiwa i audio. Nie deklaruje pełnej akceptacji stabilnej wersji, natywnego transportu MCP ani działania hosta przez 32 min.
- Wymagane CI dokładnego drzewa, niezależna weryfikacja pakietu i jawna autoryzacja aktualizacji prywatnego wydania. Nie zmieniono aktywnych harmonogramów.

# GitHub AutoPilot 0.42.1-1 — prywatny kandydat rozwojowy

- Zintegrowane poprawki AP-105–112 i AP-111 z PR #161–162; bounded evidence, stable executable and FFI snapshots, wspólny korpus testowy oraz metadane kompilacji.
- PR #163–164: plan CI-WAIT-RESUME i synchroniczny lokalny moduł z callbackami, sześć testów kontraktu; CI poprzedniego kandydata 47490424570 SUCCESS.
- Instrukcje hosta: pauza 15/30/60 s, maks. 12 odczytów, Retry-After, zachowanie terminu, checkpoint i powrót do kolejki po niezależnej weryfikacji. Integracja rzeczywistego wykonawcy/runnera oraz test hosta pozostają otwarte. Nie deklaruje pracy w tle.
- Wymagane CI dokładnego drzewa, weryfikacja pakietu i prywatna aktualizacja; pełna akceptacja stabilnego 0.42.1 niepotwierdzona.

# GitHub AutoPilot 0.42.0-2 — prywatny kandydat rozwojowy

- Naprawa brakującego znacznika czasu w renderowaniu diagnostyki dla DEBUG 0–4; test RED na ff8b60741d654f63fac812ebc12ca0eb8ccef677, GREEN na f59bb920d0ca9ebcaafda39f5067b911c43b8c9a (CI 47437882048).
- Domyślny budżet 32 minuty od obserwowanego odbioru polecenia (pierwsza obserwacja jawnie jako zastępstwo), 180 s na commit ograniczone pozostałym czasem; testy CI 47438230088 SUCCESS.
- Ujednolicono instrukcje hosta, zegar również przy VERBOSE/DEBUG 0–4, zachowano istniejące prompty, zakres i uprawnienia. Nie zapewnia natywnego zegara ani wykonywania w tle; pełna ewaluacja hosta otwarta.
- Kandydat wymaga pełnego CI i kontroli pakietu przed aktualizacją.

# GitHub AutoPilot 0.42.0-1 — prywatny kandydat rozwojowy

- Uzgodniono linię AP-097–117 z aktualnym main; PR #137 na dokładnym SHA a0ea1ba207d452aae32059a1f9ea181eb91d8105: 13 workflow i 16 jobów SUCCESS.
- Repozytorium zawiera eksperymenty Rust/C++/ASM/Go/WASM, FFI, adapter procesu, SIMD, NEON, ZIP, SoXR i pomiary zasobów. Pakiet aktualizuje instrukcje optymalizacji, nie zawiera binariów ani nowego transportu MCP.
- Zachowano tożsamość wtyczki i domyślne prompty; pełna ewaluacja hosta, PGO, dalsze integracje i bramki stabilnej wersji pozostają otwarte.
- Wymagane CI dokładnego drzewa wydania i weryfikacja prywatnego pakietu przed aktualizacją.

# GitHub AutoPilot 0.41.2-1 — kandydat rozwojowy

- Domyślna hierarchia trzech kolejnych wersji roadmapy, 27 zadań, do 81 merytorycznych commitów; jawne nadpisania.
- Rozszerzona lista rozpoznania integracji, znaczniki czasu, ASCII i kooperacyjny heartbeat 60 s.
- Zawiera linię lokalnego koordynatora 0.40 i referencyjną optymalizację 0.41 z PR #88; bez deklaracji natywnej aktywacji, pomiarów hosta ani pełnej akceptacji AP-025.
- Równoległe PR #84–86 wymagają osobnego uzgodnienia; nie nadpisano ich.

# GitHub AutoPilot 0.39.9-9 — kandydat rozwojowy

- Uzgodniono mechanizmy diagnostyczne PR #68 z aktualnym main, bez nadpisywania nowszych napraw.
- Rozłączność job ID między wymaganymi workflow, kontrola runAfter i zachowanie precyzyjnych przyczyn niepełnych stron.
- Przenośny inwentarz Skill Generator: nazwy zastrzeżone, Unicode NFC, wielkość liter i kolizje plików z katalogami.
- PR #74: jawne znaczniki czasu CI, limit ponowień przy potwierdzonym braku skutku oraz przyczyny bootstrap (10 metod regresyjnych).
- PR #75: ponowna kontrola inode i metadanych lokalnej blokady, ciągłość rezerwacji i niezmienne skróty Work oraz wyniku Watchdoga (11 metod regresyjnych).
- Łącznie 38 nowych metod regresyjnych względem 0.39.9-8. CI poprzednich kandydatów #73–75 zakończyło się sukcesem; końcowe drzewo wydania wymaga odrębnego pełnego CI. AP-025 BLOCKED, ewaluacja hosta otwarta.

# GitHub AutoPilot 0.39.9-8 — wydanie prywatne

- Scalono PR #69–72, pełne CI 47315112073 zakończone sukcesem; main fe037318b112a3a43245a3831ce1d1f4d28c912e.
- Prywatne wydanie 0.39.9-8 zweryfikowano: 74 pliki, 25 umiejętności; 73 identyczne bajtowo, jeden manifest identyczny semantycznie.
- Nie deklarowano pełnej ewaluacji zachowania hosta.

# GitHub AutoPilot 0.39.9-7 — kandydat rozwojowy

- Integruje historie PR #62–63 z zaliczonym CI, bez deklaracji ich scalenia.
- Odporność instalacji zależności audio, rzeczywisty test SoXR, wczesne regresje.
- Kontrola zakresu odczytu i zapisu oraz testy lokalnego Git i świeżości HEAD.
- Nieuzgodniony zapis pozostaje ACTIVE, oczekujące CI VERIFY, potwierdzony wynik kwalifikuje się do DONE po deduplikacji identyfikatora.
- 15 nowych metod testowych względem #63. Pełne CI tego kandydata i ewaluacja hosta pozostają wymagane. AP-025 BLOCKED.

# GitHub AutoPilot 0.39.9-6 — kandydat rozwojowy

- Komplet 24 dodatkowych profili instruktażowych AP-073–096 i kanoniczny koordynator.
- Integracje aplikacyjne, przeglądarka, kompozycja wtyczek, współbieżność oraz profile ONNX, multimediów, kursów i badań źródłowych.
- Zachowane V5.1 i CODE-REPAIR-DISPATCH-V1, testy kontraktów, zgody i bramki wydawnicze.
- AP-073–096 PARTIAL; AP-025 BLOCKED. Bez deklaracji pełnych testów hosta.

# GitHub AutoPilot 0.39.9-5 — kandydat rozwojowy

- Scalono #56, #57, #58 na main z potwierdzoną zgodnością drzew; wcześniejsze #52, #54, #55 zastąpione przez zintegrowaną historię.
- 16 dodatkowych profili instruktażowych, kanoniczna kolejka, bramka V5.1 i bezpieczna propozycja migracji harmonogramów.
- CODE-REPAIR-DISPATCH-V1 rozdziela odczyt metadanych, odczyt kodu, weryfikację ustalenia, plan testu i przygotowanie poprawki; 13 testów pomocnika.
- Bez deklaracji pełnej ewaluacji hosta ani zmiany aktywnych harmonogramów. AP-025 BLOCKED.

# GitHub AutoPilot 0.39.9-4 — kandydat rozwojowy

- Zawiera historie PR #53, #54, #55 (dokładne CI obu zadań zakończone sukcesem na ich wcześniejszych SHA).
- 12 dodatkowych profili AP-073–084, zachowany kanoniczny koordynator.
- V5.1: brak pracy nie jest powodem stop; kontrolowane zakończenie, dowody zakresu i czasu, nieuzgodnione zapisy i bezpieczny punkt wznowienia.
- Migracja V3 → V5 z kontrolą SHA-256, zachowaniem bajtów oryginalnego tekstu i testami regresji; bez automatycznej zmiany harmonogramów.
- Pełne CI tego kandydata i realna ewaluacja hosta pozostają wymagane. AP-025 BLOCKED.

# GitHub AutoPilot 0.39.9-3 — kandydat rozwojowy

- Zintegrowano historię PR #52 i dodano profile AP-077–080; łącznie osiem dodatkowych profili.
- Rozszerzono walidację generatora: niejawne wartości YAML, kolizje ścieżek, nieprawidłowy inwentarz; testy statyczne zgodności wszystkich profili.
- Zapisano zweryfikowane dowody prywatnej publikacji 0.39.9-2.
- Brak deklaracji stabilności lub pełnej ewaluacji hosta. AP-025 pozostaje BLOCKED.

# GitHub AutoPilot 0.39.9-2 — kandydat rozwojowy

- Zintegrowano PR #41, #49 i #50: 96 pakietów AP, zachowane wcześniejsze statusy i dowody publikacji, audyt biblioteki skills.
- Dodano trzy profile instruktażowe AP-073–075, bez drugiej kolejki i nowych uprawnień.
- AP-025 pozostaje BLOCKED; to nie jest stabilne wydanie ani potwierdzenie wykonania w rzeczywistym hoście.

# GitHub AutoPilot 0.39.9-1 — kandydat 0.39.9

- Zachowuje integrację 0.39.8-1 i dodaje oddzielny audyt macierzy hostów związany z dokładną wersją i SHA.
- Raportuje PASS, FAIL, BLOCKED, NOT_RUN oraz odrębne listy nierozstrzygniętych kryteriów; nie uznaje nawet pełnego rejestru PASS za dowód zweryfikowanej autentyczności wykonania.
- Siedem nowych testów regresji; wymagane CI konkretnego drzewa, niezależne dowody hostów i kontrola pakietu.
- AP-025 pozostaje BLOCKED: brak pełnych testów rzeczywistych hostów, A/B, wytrenowanych modeli i dużego transportu. Kandydat nie stanowi stabilnego wydania 0.39.9.

## Historia 0.39.8-1

- Integracja PR #43–46 z zachowaniem historii; każdy źródłowy PR zaliczył wymagane zadania verify i bwe-cpu.
- ROBOT-ALWAYS, domyślne VERBOSE 4 / DEBUG 4, kompatybilność poziomów 0–3 i ASCII.
- Ścisły SemVer bootstrap, prywatne lokalne blokady, kanoniczny Base64 oraz walidacja metadanych strumienia przed odczytem.
- Wymagane osobne CI zintegrowanego drzewa, weryfikacja pakietu i publikacji. AP-023/024 pozostają PARTIAL; AP-025 pozostaje BLOCKED bez dowodów rzeczywistych hostów, dużego transportu i audio. Nie jest to stabilne 0.39.8.

## Historia 0.39.5-7

- Świeży HEAD, kontrola stanu checkpointu, ochrona zapisanych skutków i zależności między projektami; brak ślepego replay.
- Adaptacja oparta na nowych jednostkach DONE, ścisły bootstrap, kontrola pochodzenia źródeł, uprawnień, zakresu i pokrycia przeglądu.
- Rozpoznawanie aliasów integracji, obsługa blokad zasobów, bezpieczne przekazanie Work oraz mobilne grupowanie raportów bez utraty dowodów.
- Prywatny i publiczny ZIP: kontrola manifestów i niejawnych plików, odrzucanie nieskończonych liczb JSON, weryfikacja bajtów przed atomową podmianą.
- Rejestr historycznych dowodów implementacyjnych jest oddzielony od testów rzeczywistych hostów. Brak deklaracji zaliczenia Android, Work, harmonogramów, natywnego eksportu lektora lub wytrenowanych wag BWE bez niezależnych dowodów.
- Wersja źródłowa kandydata; instalacja 0.39.4 pozostaje odrębna. Scalenie i publikacja wymagają osobnej autoryzacji.

- Dynamiczne rozpoznawanie dostępnych narzędzi i umiejętności przy każdym przebiegu, z autoryzacją per czynność i bez zamkniętej listy dostawców. Lokalny selektor jest referencyjny; host nadal odpowiada za odkrycie i wykonanie.
- CI: stabilny obraz Ubuntu 24.04, warunkowa instalacja zależności audio oraz jawne sprawdzenie FFmpeg, FFprobe, SoXR i eSpeak; zachowane obowiązkowe testy.

## Granice wydania 0.39.5.1

- Zachowane wszystkie historyczne zmiany z d54a11fce56f241b147dfa3721c706854d91e978; nowe moduły V2 mają osobną gałąź integracyjną.
- Wyniki rzeczywistych hostów, niewykonane scenariusze i braki dowodów pozostają jawne. Prerelease nie zastępuje testu stabilnego 0.39.5.
- Kontrolę pakietu i prywatną publikację potwierdza się osobno.

## Historia 0.39.4

- Zachowuje wydanie 0.39.3: live status, znaczniki czasu, domyślny MP3/SoXR, Piper, kontrolowany transfer BrowserAct i eksperymentalny HiFi-GAN BWE.
- Rozpoznaje pełny nagłówek migracji harmonogramu i odrzuca deklaracje sukcesu z niewykonalnego lub niespójnego planu startowego.
- Waliduje przesunięcie strefy czasowej i chroni istniejący budżet czasu przy zapisie następnej rewizji.
- Zachowuje operationKey i niemalejący licznik prób w kolejnych rewizjach; nie pozwala usuwać zadań ze śladami wykonania.
- Weryfikuje znane skutki w kolejce READY przed nowym zapisem na tej samej gałęzi.
- Klasyfikuje ponowienia na podstawie dowodów: maksymalnie trzy próby, uzgodnienie nieznanego zapisu, ponowna kontrola HEAD/blob, respektowanie Retry-After także przed readback.
- Chroni historię DONE, dowody, kryteria akceptacji i zapisane SHA; odrzuca powtórne użycie tych samych identyfikatorów CI w odrębnych wymaganych workflow.
- Wszystkie trzy planery pomijają wyczerpane próby READY, zachowując możliwość weryfikacji znanego skutku i odzyskania ACTIVE/VERIFY.
- Migracja obsługuje jawny wariant nagłówka BrowserAct i zachowuje końce wierszy LF/CRLF.
- Prywatny ZIP jest weryfikowany przed atomową podmianą; odrzuca niejednoznaczne manifesty, ukryte zagnieżdżone pliki i dowiązania wyjściowe.
- Lokalny wykonawca odczytuje dosłowne ścieżki Git w formacie NUL, uwzględnia obie strony przeniesień, kontroluje HEAD i gałąź po powrocie z procesu oraz sprawdza zakres indeksu przed commitem. Stan rzeczywistego lokalnego wykonania musi być poza worktree lub ignorowany przez Git i nie może trafiać do metadanych Git. Nie jest to piaskownica dla nieufnego wykonawcy.
- Współbieżność: osobne przestrzenie nazw sesji i gałęzi, warunkowe zapisy współdzielonych ref, lokalne blokady checkpointu i runnera, zachowanie identyfikatora sesji w kolejnych rewizjach oraz kontrola pochodzenia receipt Work. Bez deklaracji globalnej blokady rozmów ChatGPT.
- Przeniesiono poprawkę 0.38.1 dotyczącą kanonicznych identyfikatorów operacji i zastrzeżonych dostawców; dodano backlog rozwoju 0.39.x/0.40.x.
- Manifesty i instrukcje źródłowe są przygotowane do kontroli pakietu; to nie jest potwierdzenie scalenia, publikacji ani wdrożenia do harmonogramów.
- Nie potwierdzono działania natywnego eksportu lektora, wytrenowanych wag BWE ani inferencji na Androidzie. Pakiet pozostaje skills-only, Python stanowi pomocnicze narzędzia deweloperskie.

## Historia 0.39.2

- Includes 0.39.0 deadline and Hi-Res audio profiles, 0.39.1 Piper and Browser/Work handoff, plus BrowserAct Cloud v3 artifact transfer, integrity and recovery.
- GitHub-first startup, distinct unknown versus denied access, conservative schedule prompt migration, VERBOSE 3 and DEBUG 3 defaults, safe structured diagnostic records.
- Existing private plugin identity, onboarding prompts and audience preserved. Public draft remains incomplete and is not submitted.
- No guarantee of automatic native plugin availability. Live BrowserAct account and native Read Aloud export remain unverified; offline HTTP fixtures and real FFmpeg conversion are covered by CI.
- Python helpers are developer tooling; the installed package is skills-only. Publishing does not create an always-running process or modify schedules.

## 0.39.5.2 — Julia Gateway i Work
- Zintegrowano cztery referencyjne moduły V2 i zestawy testów na bazie wydania 0.39.5-1.
- Trwały zamiar, CAS, izolacja gałęzi, zaufana polityka CI, autoryzacja przy wywołaniu, korelacja Work ID i numeru próby, niezależne dowody.
- Ponowna kontrola HEAD po rezerwacji, przed wywołaniem adaptera; brak transportu nie jest wykonaniem.
- Dynamiczne rozpoznawanie integracji i wszystkie historyczne funkcje pozostają zachowane; testy hosta i rzeczywiste adaptery nadal wymagają osobnego dowodu.

## 0.39.5.3 — Portfel, priorytety i budżet
- Zgodne wstecznie filtrowanie nowych EXECUTE bez blokowania uzgadniania wcześniejszych skutków.
- Limity globalne i per projekt, rezerwa na zapis, dopasowanie szacowanego czasu i opcjonalne ograniczone starzenie priorytetu.
- Rezerwacje z numerem próby, rewizją oraz zakazem automatycznego odnowienia zużytego limitu; ochrona gałęzi przed nowym zapisem przy nieuzgodnionym skutku.
- Profil etapów Moodle i rozróżnienie ukończonych jednostek od rozpoczęć, odczytów i commitów.
- Trwałość, autoryzacja, zegar, dowody i rzeczywiste uruchomienia pozostają obowiązkiem wykonawcy. Nie zmieniono harmonogramów ani istniejących kursów.

## 0.39.5.4 — Watchdog, Monitor i Recovery
- Kooperacyjna diagnostyka stanu Work z powiązaniem tożsamości, rewizji, prób, znaczącego postępu i rzeczywistych obserwacji czasu.
- Rozróżnienie oczekiwania, braku adaptera, potwierdzenia platformy, nieuzgodnionego skutku, weryfikacji i zakończenia budżetu; respektowanie Retry-After.
- Kwarantanna gałęzi po FAILED do niezależnego uzgodnienia zakończenia i skutków; zachowanie FAILED, bez automatycznego ponowienia.
- Odmowa nowego dispatch z brakującą lub nieprawidłową polityką weryfikacji.
- Instrukcje dla bezpośrednich operacji GitHub i kursów Moodle. Brak deklaracji samoczynnego uruchomienia hosta, harmonogramu, działania w tle lub importu Moodle.

## 0.39.5.5 — Raportowanie, Android i wydajność
- Agregacja różnicy checkpointów z ochroną przed powtórnym liczeniem przebiegów, zadań i operacji; pokrycie pomiarów i jawne null.
- Zwięzła prezentacja mobilna i odrębny benchmark FULL/MOBILE bez mieszania symulacji i hosta.
- Rozdzielenie standardu liczbowego i jakości Moodle, aktualności dowodów oraz rzeczywistego importu.
- Protokół raportu do Julii bez automatycznego transportu ani ujawniania prywatnych identyfikatorów. Nie deklaruje poprawy wydajności Androida bez rzeczywistych danych.

## 0.39.5.6 — etapowy transfer artefaktów i weryfikacja
- Kontrakt bezstratnego transferu, ostrożny limit 1 MiB, bezpieczne ścieżki, brak nadpisywania konfliktów, pełny odczyt i sumy.
- Rzeczywista próba zapisu binarnego PNG na izolowanej gałęzi za pomocą GitHub create_blob/tree/commit/update_ref i odczytu base64. Lokalny test względnego odsyłacza oraz rejestru multimediów.
- Uzupełnienie instrukcji odkrywania integracji, Moodle, audio i raportowania. Brak dostępnego mostu bajtów oznacza blokadę, nie sukces.
- Wydanie etapowe nie zamyka historycznej macierzy ewaluacji hosta, nie potwierdza eksportu poszczególnych dostawców ani natywnego importu Moodle. Pozostają dalsze testy integracji.

## 0.39.5.7 — GitHub Releases i finalizacja
- Autoryzowany protokół GitHub Releases: przygotowanie, draft, kontrola plików, publikacja prerelease i niezależny readback. Brak nadpisywania tagów i konfliktów.
- Przyrostowe poprawki runnera, strumieniowa kontrola plików, ograniczony import audio, macierz Hi-Res i pomiar porównawczy BWE z gałęzi finalizacyjnej.
- CI na main po scaleniu; wydania wymagają odrębnego jawnego żądania. Brak deklaracji zaliczenia ewaluacji hosta i stabilnego wydania.
