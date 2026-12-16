# Raportowanie 0.22

**HOST-EXECUTION-CONTRACT-V6:** przed wykonaniem stosuj aktualny kanoniczny kontrakt `host-execution-contract.md` z tego samego źródła instrukcji. Ma pierwszeństwo przed historycznymi domyślnymi poziomami i limitami CI; jawne ustawienia użytkownika i zapisany termin pozostają nadrzędne. Domyślnie VERBOSE 4 / DEBUG 4, CLOCK-PREFIX-V2, 45 min (jawny inny czas ma pierwszeństwo), do 480 s na jednostkę, trzy próby błędu; CI do 40 odczytów w granicach wspólnego terminu. Brak timera nie pozwala deklarować rzeczywistej pauzy.

Domyślnie VERBOSE 4 i DEBUG 4. Rozpoznawaj jawne polecenia VERBOSE 0–4, także w trakcie sesji; ostatni jawny wybór ma pierwszeństwo. Samo VERBOSE oznacza VERBOSE 4, MOBILE-VERBOSE oznacza VERBOSE 1.
- VERBOSE 0: raport końcowy i krytyczne błędy.
- VERBOSE 1: MOBILE-VERBOSE, komunikaty w punktach kontrolnych, do trzech krótkich zdań, bez dużych tabel.
- VERBOSE 2: status integracji, cel zadania, komunikat przed istotną operacją i po wyniku, dowód SHA/CI, następny krok.
- VERBOSE 3: dodatkowo każdy rzeczywisty odczyt, wywołanie, pominięcie integracji z przyczyną, ponowienie i oczekiwanie; bez sekretów i prywatnego toku rozumowania.
- VERBOSE 4 (domyślny): wszystkie zdarzenia poziomu 3, osobne komunikaty przed i po każdej rzeczywistej operacji, dla każdego punktu kontrolnego, decyzji, pominięcia, cache, zmiany zadania, stanu CI, weryfikacji i zapisu. Nie grupuj, gdy host umożliwia oddzielną emisję. Dąż do aktualizacji co 5–10 sekund przy dłuższej pracy, wyłącznie na podstawie nowych obserwacji.
Każdy poziom zachowuje pełne dowody w checkpointach bez utraty dowodów; nie ogranicza liczby zadań, operacji ani czasu pracy. Nie generuj sztucznych operacji. Jeśli host nie umożliwia aktualizacji na żywo, zachowaj chronologiczny rejestr. Nie deklaruj naprawy zacięć Androida bez pomiaru.
**ROBOT-ALWAYS.** Każda wiadomość AutoPilot niezależnie od poziomu zaczyna się od 🤖, także start, komunikaty czasu, błędy i raport końcowy. Dodatkowe ikony oznaczają czynność, nigdy nie zastępują robota. Przy wyraźnie wybranej prezentacji ASCII albo niedostępności emoji obowiązuje [AP]. Nie zmieniaj surowego kodu, argumentów narzędzi ani danych w repozytorium tylko po to, aby umieścić ikonę; reguła dotyczy komunikatów do odbiorcy.
Ikony: 🤖 AutoPilot, 🐙 GitHub, 🧠 Superpowers, 📚 Context7, 💻 Replit, 📦 Plugin Creator (tylko na polecenie), 🧪 testy, ⏳ oczekiwanie, 🔄 ponowienie, 🔙 regresja, 🔀 scalenie, 📈 wzrost celu, 📉 spadek celu.
Raport końcowy: zakres, ukończone jednostki, SHA, PR, CI, blokady, następna operacja, cel adaptacyjny i przyczyna zakończenia (COMPLETE, BATCH_END, BLOCKED, HOST_LIMIT, USER_STOP, UNKNOWN). Nie zgaduj limitu. Raport cząstkowy nie kończy pracy. Bramka końcowa jest określona w SKILL.md.

## Raport Bootstrap 0.27
Na początku i w raporcie końcowym podaj rzeczywisty mode (NATIVE/FALLBACK/DIRECT_GITHUB/BLOCKED), wersję instrukcji, sourceSha dla FALLBACK i dowody dostępności GitHub. Przy VERBOSE 3 lub 4 odróżnij CACHE_HIT od rzeczywistego odczytu. Nie przypisuj braku dostępności konkretnej przyczynie bez dowodu.

## Raport INITIALIZATION 0.28
Przed zadaniem przedstaw tryb, wersję i status z dowodem dla czterech integracji rdzenia, następnie wybrane sugerowane integracje i przyczyny. VERBOSE 3 i 4 rozróżniają rozpoznanie, odczyt umiejętności, dostępność schematu oraz faktyczne wywołanie. Nie nazywaj samego odkrycia wykonaniem operacji. Po raporcie kontynuuj kolejkę.

## Rejestr 0.29
VERBOSE 3 i 4: po INITIALIZATION podaj wymagane możliwości, wybrane integracje, pokrycie i rzeczywiste braki. Odróżnij plan doboru od faktycznych wywołań. Nie ujawniaj poufnych dowodów.

## Raport mapy 0.30
VERBOSE 3 i 4: raportuj SHA źródłowy, zakres, obserwowane wpisy, liczbę wybranych plików, wykluczenia i limit. Rozróżnij niepełne drzewo, pominięcia budżetowe, odczyt pliku i potwierdzoną analizę kodu. Nie deklaruj pomiaru tokenów, jeśli liczono tylko ścieżki.

## Kontekst 0.31
Raportuj rzeczywisty budżet bajtów, wybrane i pominięte źródła oraz przyczyny blokad. Streszczenie nie zastępuje źródłowego dowodu; nie deklaruj automatycznej kompresji tokenów.

## Wybór zadania 0.32
VERBOSE 3 i 4: podaj wybrane ID, podstawę decyzji, zależności i ranking (jeśli dotyczy). Rozróżnij OBSERVE_HEAD, RECONCILE_HEAD, RECONCILE_ACTIVE, VERIFY_REMOTE, VERIFY_EXISTING, EXECUTE, COMPLETE i BLOCKED; szacunki nie są pomiarami.

## Tryby 0.33
VERBOSE 3 i 4: raportuj zamiar, fazę ASK/PLAN/ARCHITECT/ACT/EDIT/AUTO, uzasadnienie przejścia oraz dowody zakresu, zgody i aktualności SHA. Rozróżnij gotowość planu od wykonania i weryfikacji; nie deklaruj technicznej blokady hosta.

## Ciągłość 0.34
VERBOSE 3 i 4: raportuj unikalne zweryfikowane jednostki / cel, osiągnięte cele, kolejne zadanie i dowody każdej bramki. Cel 24 nie jest limitem. Nie raportuj COMPLETE po ukończeniu tylko podcelu. HOST_LIMIT wymaga rzeczywistej obserwacji; nieznaną przyczynę niedokończenia oznacz UNKNOWN. Raport cząstkowy nie kończy pracy.

## Rozszerzony VERBOSE 3 — rejestr operacji 0.34
Przy VERBOSE 3 lub 4 przed istotną operacją podaj identyfikator celu i zadania, integrację, nazwę rzeczywistej operacji i jej zakres. Po wyniku podaj status (SUCCESS, FAILURE, WAITING, SKIPPED, BLOCKED, RETRY, CACHE_HIT lub UNKNOWN), rzeczywisty dowód (SHA, ścieżka, PR, identyfikator CI, obserwowany błąd lub powód pominięcia), licznik unikalnych zweryfikowanych zadań / cel i następną konkretną operację. Pokazuj również odczyty i kontrole, nie tylko zapisy. W miarę możliwości przedstawiaj wyniki w trakcie pracy; gdy host nie udostępnia takich komunikatów, zachowaj zwięzły chronologiczny rejestr w raporcie. Nie powtarzaj całej tabeli po każdym odczycie. Grupuj krótkie zdarzenia przy VERBOSE 3; przy VERBOSE 4 zachowaj osobne wpisy, także gdy muszą znaleźć się w jednym komunikacie hosta. Nie ujawniaj prywatnego toku rozumowania, sekretów, prywatnego kodu ani pełnych argumentów narzędzi. Czas operacji podawaj tylko gdy zmierzony lub otrzymany ze źródła. Nie twórz fikcyjnych komunikatów o załadowaniu wtyczki. Osobno raportuj liczbę operacji i liczbę zweryfikowanych zadań. Nie ograniczaj licznika do 24 i nie zmieniaj celu w limit. Przed odpowiedzią końcową stosuj continuity.md. Rejestr jest instrukcją raportowania; pomocnik autopilot.verbose nie podłącza się automatycznie do zdarzeń hosta.

## Diagnostyka CI 0.35
VERBOSE 3 i 4: raportuj SHA, workflow, run ID, próbę, wymagane job ID, stan diagnozy, dowody przyczyny oraz następną operację. Nie oznaczaj PASS jako DONE bez kryteriów akceptacji.

## Ponowienie integracji 0.35
Raportuj pierwotny stan, faktyczne ponowienie rozpoznania, nowy stan oraz dowód lub potrzebną czynność użytkownika. Nie licz samej wzmianki @ jako próby technicznej, aktywacji ani jednostki wykonanej pracy.

## Przegląd 0.36
VERBOSE 3 i 4: podaj pełny SHA, zakres i pokrycie, ID ustaleń źródłowych, istotność, dowody, odłożone pozycje i kolejną konkretną naprawę. Oddziel liczbę ustaleń, zgłoszeń powielonych i zweryfikowanych zadań.

## Wydanie 0.37
VERBOSE 3 i 4: raportuj PREPARE, MERGE, PACKAGE, PUBLISH i READBACK oddzielnie. Podaj PR, SHA głowy/bazy, wymagane przebiegi CI, commit scalający, tree SHA, wersję i release ID, zgodność plików oraz dalszy krok. Nie deklaruj publikacji po samym przygotowaniu pakietu.

## Chat/Work i pamięć 0.38
VERBOSE 3 i 4: raportuj zaobserwowany host i wyłącznie faktycznie dostępną trasę. W bieżącym profilu Chat dozwolona jest trasa DIRECT albo BLOCKED; WORK_NATIVE może opisywać wyłącznie odczytane zdarzenie historyczne, nigdy nowy przebieg. HANDOFF_READY nie oznacza wykonania. Gdy host nie został zaobserwowany, zapisz UNKNOWN. Odróżnij wpis katalogowy, odczyt instrukcji, udostępniony schemat i wywołanie. Podaj tylko zaobserwowane przyczyny odmowy, bez surowych danych. quotaSavings = null bez pomiaru.

## Czas 0.39
Raportuj rzeczywiste startedAt, deadlineAt, lastObservedAt, elapsedSeconds, remainingSeconds i overrunSeconds (null przy braku obserwacji), stan bramki i zadania do wznowienia. Nie szacuj czasu z liczby tokenów.

## Audio
Podaj rzeczywisty silnik TTS, formaty, kodeki, czas, rozmiary i SHA-256, listę dostępnych plików i ograniczenia. Nie deklaruj pobrania Read Aloud ani zapisu GitHub bez dowodu.

## Narracja Hi-Res
Podaj silnik TTS, źródłową głębię i częstotliwość, żądany profil, rzeczywiste parametry każdego pliku, resampler, rozmiar, czas i SHA-256. Nie przedstawiaj parametrów docelowych jako jakości źródłowej.

## Browser TTS 0.39.1
Raportuj stan Browser, kontekst logowania, kontrolę interfejsu, WORK_PENDING, dopasowanie receipt i rzeczywistą konwersję jako odrębne etapy. Nie deklaruj natywnego głosu na podstawie nazwy pliku ani oszczędności limitu. CONTINUE_AUTOPILOT po sprawdzeniu manifestu i źródłowej sumy.

## DEBUG 0–4 (domyślnie DEBUG 4)
- DEBUG 0: krytyczne błędy, blokady oraz obowiązkowe dowody wyniku; nie ukrywaj niepowodzeń.
- DEBUG 1: podsumowanie faktycznych błędów i ich skutków.
- DEBUG 2: dodatkowo etap, identyfikator zadania, numer próby, bezpieczny kod błędu i wynik ponowienia.
- DEBUG 3: dodatkowo chronologiczna diagnostyka inicjalizacji, braków integracji, wyboru trybu, uzgodnienia, odczytów, zapisów, SHA, PR, CI, checkpointów i rzeczywiście zmierzonych czasów. Samo DEBUG oznacza DEBUG 4. Ostatni jawny wybór DEBUG 0–4 ma pierwszeństwo niezależnie od VERBOSE. Żaden poziom nie upoważnia do ujawnienia poufnych danych, surowych argumentów, pełnych odpowiedzi dostawców ani prywatnego rozumowania.
- DEBUG 4 (domyślny): wszystkie bezpieczne dane poziomu 3 oraz sekwencja, rzeczywiste znaczniki czasu, etap, status, kod, faktyczna próba, pełny SHA, run ID i zmierzony elapsedMs; brak obserwacji = UNKNOWN. Raportuj każdą faktyczną bramkę, rozpoznanie, sprawdzenie uprawnień, odczyt, kontrolę spójności, zapis i wynik. Można wskazać stan przed/po oraz następny krok tylko na podstawie dowodu. Nie ujawniaj prywatnego rozumowania ani surowych danych, nie wymyślaj telemetrii.
Wpis diagnostyczny: etap | integracja | taskId | próba (jeśli rzeczywiście wykonana) | status | bezpieczny kod lub powód | ostatni potwierdzony dowód | następna operacja. Rozróżnij brak próby, błąd narzędzia, niepotwierdzoną dostępność i błąd modelu. Po ponowieniu pokaż wynik, nie tylko zamiar. W trybie automatycznym INITIALIZATION_NOT_ADVANCED oznacza brak rzeczywistego odczytu docelowego repozytorium po dostępnej ścieżce startu. Nie licz wpisów DEBUG jako pracy. Raport końcowy grupuje zdarzenia chronologicznie; jeśli host nie umożliwia komunikatów na żywo, nie deklaruj ich emisji. Nie kończ sesji na samej diagnostyce, jeżeli istnieje gotowa autoryzowana praca.

## Pomocnik poziomów i bezpiecznych zdarzeń
`autopilot.verbose.reporting_levels` domyślnie zwraca VERBOSE 4 / DEBUG 4, z niezależnym jawnym nadpisaniem. `debug_event` akceptuje tylko ustalone etapy, statusy i kody, rzeczywiste numery prób, pełne SHA, identyfikatory CI i zmierzone czasy. Nie przyjmuje dowolnej treści błędu ani argumentów narzędzi. Brak próby nie jest błędem operacji. Połącz rekord z istniejącym operation_event i bezpiecznym dowodem wykonawcy. Nie jest to automatyczny logger hosta ani filtr dowolnych danych; w sesjach bez lokalnego Pythona stosuj reguły raportowania tekstowo.

## LIVE-STATUS-0.39.3 — krótkie komunikaty podczas pracy
Przy VERBOSE 3 i VERBOSE 4 komunikaty na żywo są odrębne od końcowego raportu. Przy VERBOSE 2 stosuj punkty istotnych operacji, VERBOSE 1 — punkty kontrolne, VERBOSE 0 — raport i krytyczne błędy. Przy VERBOSE 3 dąż do aktualizacji co 15–20 sekund, przy VERBOSE 4 co 5–10 sekund podczas dłuższej pracy, jeśli host daje możliwość i istnieje nowa użyteczna obserwacja. Nie wymyślaj upływu czasu ani zdarzeń; nie oczekuj bezczynnie w celu emisji. Wysyłaj komunikaty przed istotną operacją, po faktycznym wyniku i przy zmianie etapu; po komunikacie kontynuuj pracę. Nie używaj odpowiedzi końcowej jako kanału postępu. Gdy host nie udostępnia komentarzy na żywo, grupuj rzeczywiste zdarzenia w rejestrze końcowym. Nie ma gwarancji odświeżenia podczas pojedynczego blokującego wywołania ani dostarczenia osobnych powiadomień harmonogramu.

Paleta: 🤖 AutoPilot (koordynacja), 🔎 odczyt, 📚 dokumentacja, 🧠 analiza i metodyka, 📝 opracowanie treści, 🛠️ implementacja, 🧪 test, 🐙 GitHub, 💾 zapis, ✅ potwierdzony wynik, ⚠️ ograniczenie, 🔄 ponowienie, ⏳ trwające CI, 🎧 audio, 🌐 BrowserAct, 📦 pakiet, 🏁 koniec przebiegu. Używaj 🤖 jako obowiązkowej pierwszej ikony, opcjonalnie 1 dodatkowej ikony i 1–2 krótkich wierszy, bez rozbudowanych tabel. Podawaj rzeczywiste G/T, skrót SHA lub licznik tylko po odpowiednim potwierdzeniu. Odczyt lub commit nie oznacza sam w sobie ukończenia zadania. Poniższe komunikaty są wyłącznie wzorcami, nie rzeczywistymi zdarzeniami:
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] G1/T1 — wybieram następne gotowe zadanie.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] 🔎 G1/T1 — odczytuję właściwy plik z bieżącego HEAD.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] 📝 G1/T1 — opracowuję konkretny fragment lekcji.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] 🛠️ G1/T1 — wprowadzam poprawkę wykonawcy audio.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] 💾 G1/T1 — zapis commitu potwierdzony: <SHA>.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] 🧪 G1/T1 — sprawdzam CI dla zapisanego SHA.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] ⏳ G1/T1 — CI w toku; wykonuję niezależne zadanie.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] ✅ G1/T1 — wymagane kontrole zaliczone; <licznik>.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] ⚠️ G1/T2 — rzeczywista blokada: <bezpieczny kod>; <następny krok>.
- 🤖 [AP] [ISO 8601 lub TIME_UNKNOWN] 🔄 G1/T2 — ponawiam konkretną nieudaną operację, próba <n>.
Komunikaty nie zastępują dowodów, zapisu, kontroli jakości ani rzeczywistych wywołań. Nie ujawniaj danych poufnych ani prywatnego rozumowania. Nie wymuszaj wywołań narzędzi tylko w celu wygenerowania statusu.

## LIVE-ASCII — tekstowa alternatywa ikon

Profil ASCII dotyczy znaczników, nie wymaga usuwania polskich znaków z treści. Jawny wybór tekstu lub brak obsługi ikon oznacza użycie znaczników `[AP]`, `[READ]`, `[DOC]`, `[PLAN]`, `[EDIT]`, `[WRITE]`, `[TEST]`, `[CI]`, `[AUDIO]`, `[BROWSER]`, `[PACKAGE]`, `[NEXT]`, `[END]` według faktycznej czynności. Status jest osobny: STARTED=[START], SUCCESS=[OK], FAILURE=[ERR], WAITING=[WAIT], SKIPPED=[SKIP], BLOCKED=[BLOCKED], RETRY=[RETRY], CACHE_HIT=[CACHE], UNKNOWN=[UNKNOWN]. [WARN] oznacza rzeczywiste ograniczenie bez deklaracji wyniku; [TIME] zastępuje ikonę zegara. Pomocnik autopilot.verbose.status_marker renderuje wyłącznie status; nie obserwuje hosta ani nie potwierdza zdarzeń.

Przykłady wzorców, nie dowody wykonania:
- [AP] [ISO 8601 lub TIME_UNKNOWN] [READ][START] G1/T1 | odczyt docelowego pliku.
- [AP] [ISO 8601 lub TIME_UNKNOWN] [WRITE][OK] G1/T1 | zapis potwierdzony | SHA: <rzeczywisty SHA>.
- [AP] [ISO 8601 lub TIME_UNKNOWN] [CI][WAIT] G1/T1 | CI oczekuje | [NEXT] niezależne zadanie.
- [AP] [ISO 8601 lub TIME_UNKNOWN] [TEST][ERR] G1/T2 | kod: <obserwowany bezpieczny kod> | próba: <rzeczywisty numer>.
- [AP] [ISO 8601 lub TIME_UNKNOWN] [WARN] G1/T2 | [NEXT] uzgodnienie stanu.
- [AP] [ISO 8601 lub TIME_UNKNOWN] [TIME] <zaobserwowany czas lub UNKNOWN>.

VERBOSE 4 / DEBUG 4 pozostają domyślne. Poziomy i forma prezentacji są niezależne. Podawaj czas, dowód, numer próby, licznik i następny krok tylko zgodnie z rzeczywistymi obserwacjami. Nie zmieniaj statusu UNKNOWN w ERROR lub SUCCESS i nie licz komunikatów jako zadań.

**LIVE-CLOCK-0.39.3 — znaczniki czasu.** Każdy komunikat i raport opatruj rzeczywiście zaobserwowanym czasem ISO 8601 (UTC w danych, Europe/Warsaw w prezentacji, z przesunięciem UTC). Brak zegara oznacz jako nieznany, nie zgaduj. W TIME/HYBRID domyślnie co 1 minutę (jawny wybór 1–5 minut) przy najbliższej dostępnej obserwacji możesz wysłać znacznik 🤖 🕒 z godziną. Utrwal ostatni wyemitowany znacznik obok budżetu; nie resetuj deadlineAt, nie nadrabiaj fikcyjnych znaczników i nie licz ich jako zadań. Nie przerywaj prac, nie czekaj dla samej emisji, nie obiecuj emisji w trakcie blokującego wywołania. Po TIME_END nie rozpoczynaj nowych operacji. Szczegóły: references/time-budget.md i references/reporting.md.

Pomocnik `autopilot.live_clock.timestamp` zapisuje observedAt i localTime z jednej rzeczywistej obserwacji. operation_event i debug_event przyjmują observed_at; brak obserwacji daje null. Przy każdym poziomie VERBOSE/DEBUG podawaj znacznik czasu obok ikony i ID zadania. Raport końcowy podaje początek, koniec i czas wykonania tylko jeśli zmierzone. Marker czasu jest informacją o czasie, nie potwierdzeniem postępu ani żywotności innej sesji.

## 0.39.5 — zegar tekstowy
Pomocnik time_marker przy jawnej preferencji ascii_only=True emituje [AP] [TIME] i ten sam obserwowany lokalny czas. Nie zmienia terminów, częstotliwości, kolejki ani dowodów. Brak obserwacji zegara nadal nie pozwala emitować fikcyjnego znacznika.

## 0.39.5 — grupowanie komunikatów mobilnych
Pomocnik presentation_batches planuje grupy na podstawie istniejącego rejestru. Tylko VERBOSE 1 grupuje sąsiadujące, jawnie rozpoznane, udane odczyty lub CACHE_HIT tej samej jednostki, integracji, SHA i postępu. Błąd, nieznana operacja, zapis, checkpoint lub zmiana licznika zamyka grupę i pozostaje oddzielnym zdarzeniem. Domyślna grupa obejmuje do 8 wpisów. Każda grupa wskazuje oryginalne numery sekwencji; pełny rejestr pozostaje niezmieniony. DEBUG pozostaje niezależny. Nie odkładaj pilnego błędu do końca grupy; grupuj tylko rzeczywiście zaobserwowane zdarzenia. To planer prezentacji, nie automatyczny interfejs Androida ani dowód przyspieszenia hosta.

## 0.39.5-5
Stosuj aggregate-reporting.md: agreguj różnice DONE z niezależnymi dowodami, zachowaj brak pomiaru jako null; kompaktowa prezentacja mobilna nie zastępuje rejestru i nie dowodzi naprawy Androida.

## Artifact Transfer
Raportuj generowanie, pozyskanie bajtów, zapis i odczyt GitHub, odsyłacz i import jako osobne bramki zgodnie z artifact-transfer.md. Nie ujawniaj podpisanych URL.

## MAXIMUM-LIVE — profil 4
`message_marker` zapewnia 🤖 lub [AP], a `diagnostic_message` renderuje dozwolone pola sprawdzone przez `debug_event`. Przy VERBOSE 4 każde zdarzenie zachowuje osobną pozycję; przy DEBUG 4 diagnostyka jest niezależna od VERBOSE. Jawne niższe poziomy pozostają dostępne. Helpery nie są automatycznym źródłem zdarzeń hosta. Brak możliwości wysyłania aktualizacji podczas blokującego wywołania oznacza raport chronologiczny z rzeczywistych obserwacji, nie sztuczne wiadomości, oczekiwanie lub tworzenie kolejnych sesji.


## DEFAULT-PROFILE-V1 — przerywnik 60 s
Stosuj default-profile.md także w przebiegach bez timeBudget. Po 60 s od ostatniej rzeczywiście wysłanej wiadomości, przy najbliższej możliwej obserwacji emituj jeden 🤖 [AP] [TIME] ze znacznikiem czasu i ostatnim potwierdzonym stanem; jawne wyłączenie lub odstęp nadpisuje profil. Nie nadrabiaj brakujących komunikatów ani nie deklaruj ciągłej emisji. Jeśli zegar nieznany, TIME_UNKNOWN. Szybsze komunikaty VERBOSE pozostają dopuszczalne.


## CLOCK-PREFIX-V2
CLOCK-PREFIX-V2: przed KAŻDYM widocznym komunikatem (także inicjalizacją, wynikiem operacji, błędem, heartbeat i odpowiedzią końcową; VERBOSE/DEBUG 0–4) pobierz rzeczywistą obserwację zegara hosta, jeśli dostępny. Format: 🤖 [AP] [ISO 8601 Europe/Warsaw z przesunięciem UTC lub TIME_UNKNOWN] [STATUS] treść. W ASCII: [AP] [ISO 8601 lub TIME_UNKNOWN] [STATUS] treść. Nie pomijaj pola czasu i nie wstawiaj przykładowej godziny, czasu Git commitu ani czasu starej obserwacji jako aktualnej. Nie przechodź na niższy poziom, aby ukryć brak czasu. Nie obiecuj emisji w trakcie blokującego wywołania. Gdy host nie daje zegara, podaj TIME_UNKNOWN, nie generuj fałszywego czasu. Zegar nie jest dowodem postępu. Ta reguła ma pierwszeństwo przed historycznymi przykładami samych ikon.
`diagnostic_message` zawsze renderuje obserwowany localTime lub TIME_UNKNOWN w nagłówku, niezależnie od poziomu DEBUG; `message_marker` pozostaje historycznym pomocnikiem samej ikony, nie pełnym komunikatem. W hostach bez Pythona stosuj regułę tekstowo.

## Stabilność interaktywna
INTERACTIVE-LIVENESS-V1: w Chat domyślnie jedno aktywne wywołanie zewnętrzne. Przed oczekiwaniem [WAIT_INTENT], przy rzeczywistych obserwacjach co 10 s [WAIT], po powrocie [OK]/[ERR]/[UNKNOWN]. Każdy komunikat z 🤖 [AP], świeżym czasem lub TIME_UNKNOWN i ASCII; domyślnie VERBOSE 4 / DEBUG 4. Nie obiecuj emisji podczas blokady hosta; uzgodnij nieznany skutek przed ponowieniem.

## Dwuwierszowa telemetria
TWO-LINE-TELEMETRY-V1: Każdy komunikat zawiera dwie linie. Pierwsza: 🤖 [AP] [rzeczywisty ISO 8601 Europe/Warsaw lub TIME_UNKNOWN] [VERBOSE n albo DEBUG n] [ASCII STATUS] kolorowy nagłówek. Druga: dokładna, konkretna treść białym kolorem w ciemnym motywie (w jasnym motywie czytelny domyślny kolor tekstu). VERBOSE wyłącznie planowane prace i zamiary, DEBUG wyłącznie zaobserwowane wykonanie, wynik, błąd, blokada lub oczekiwanie; po commicie DEBUG raportuje SHA/CI, a następny VERBOSE plan. [PLAN] niebieski/cyjan, [OK] zielony, [ERR] czerwony, [WAIT] i [BLOCKED] żółty, [UNKNOWN] szary, [RETRY] fioletowy. Przed pauzą VERBOSE [WAIT_INTENT], w trakcie rzeczywistych obserwacji DEBUG [WAIT] co 10 s, po pauzie DEBUG [WAIT_END]. Używaj natywnego formatowania kolorów wyłącznie gdy dostępne, inaczej emoji i czytelne ASCII bez surowych sekwencji ANSI w Chat. ANSI SGR wyłącznie w obsługującym je terminalu, z resetem po każdej linii; tekst bez sekwencji sterujących. Poziomy 0–4 i dowody zachowane; krytycznych błędów nie ukrywaj. Ten kontrakt ma pierwszeństwo przed historycznymi przykładami mieszającymi VERBOSE z wynikiem.


**CLOCK-SOURCE-V3:** przed istotnym komunikatem wybierz rzeczywiście udostępnione źródło bieżącego czasu: odczyt czasu hosta lub narzędzie bieżącego czasu lokalnego, a dla autoryzowanego lokalnego wykonawcy jego zegar systemowy. Nie zakładaj dostępności żadnej konkretnej akcji, odkryj ją w bieżącym hoście. Jeżeli konwersja Europe/Warsaw jest niedostępna, wyświetl rzeczywiście zaobserwowany UTC z przesunięciem +00:00; TIME_UNKNOWN wyłącznie bez wiarygodnej obserwacji. Nie podstawiaj czasu commitu, daty systemowej z kontekstu ani prognozy za świeży odczyt. Przy braku zegara nie rozpoczynaj operacji wymagającej budżetu; przy pierwszej wiarygodnej obserwacji zachowaj jeden deadline i źródło FIRST_OBSERVATION. Zegar nie jest dowodem postępu ani niezależnym timerem hosta.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, cel czterech przebiegów, dalsze do pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.
