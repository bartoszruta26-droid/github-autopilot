# Start zaplanowany / delegowany — GitHub-first
Nie istnieje tu API aktywacji prywatnej wtyczki przez tekstową wzmiankę. Sesja harmonogramu, dot, innego chatbota albo ręcznego czatu może mieć odmienny rejestr umiejętności. Wybór aplikacji i jej udostępnienie zależą od hosta.

Przed bramką stosuj default-profile.md; jawne ustawienia istniejącego harmonogramu zachowaj. Nie zmieniaj aktywnych harmonogramów samym odczytem profilu.

## Jedna bramka, konkretna następna operacja
1. Rozpoznaj rzeczywiście dostępne narzędzia GitHub i natywną umiejętność github-batch-operator. Pusta lista umiejętności nie oznacza braku GitHub. Jeżeli host udostępnia ponowne rozpoznanie, wykonaj maksymalnie jedną dodatkową próbę przy niezmienionym stanie; nie ponawiaj samych wzmianek. Ponowienia rzeczywistych przejściowych błędów wykonania/zapisu pozostają odrębną procedurą.
2. Przy odczytanej natywnej umiejętności i potwierdzonym dostępie do repozytorium wybierz NATIVE. Przy braku umiejętności oraz zgodzie na źródło zastępcze, **następna operacja GitHub** to odczyt pełnego SHA uzgodnionego ref repozytorium bartoszruta26-droid/github-autopilot. Odczytaj manifest chatgpt-plugin/plugin.json, SKILL.md oraz potrzebne referencje z tego samego SHA zgodnie z bootstrap.md. Po zgodności źródeł wybierz FALLBACK.
3. Po NATIVE lub FALLBACK nie wracaj do rozpoznawania przy niezmienionych warunkach. Następna rzeczywista operacja GitHub: odczyt aktualnego HEAD repozytorium docelowego, właściwego PR lub indeksu, oraz checkpointu, jeśli istnieje. Nie zakończ na odczycie instrukcji ani raporcie inicjalizacji.
4. Jeżeli odczyt źródła zastępczego rzeczywiście zawiódł lub nie ma zgody na to źródło, a polecenie użytkownika zawiera wystarczające niezależne instrukcje i autoryzuje pracę bez AutoPilot, wybierz DIRECT_GITHUB. To zwykła praca przez GitHub, nie natywny AutoPilot i nie zweryfikowany FALLBACK. Zachowaj wszystkie wymagania projektu. Jeśli zakres lub niezbędne uprawnienia są niepotwierdzone, blokuj zależne operacje. Brak Superpowers, Replit, Context7 czy innych opcjonalnych narzędzi nie blokuje niezależnej pracy.
5. Ustal pierwsze nieukończone zadanie z repozytorium docelowego, wykonaj, zapisz spójny wynik, odczytaj i zweryfikuj SHA, sprawdź wymagane testy; przejdź do kolejnego. Przy błędzie zapisu uzgodnij zdalny stan przed ponowieniem. Cel 24 nie usprawiedliwia sztucznych commitów. Zgody platformy, zakres i limity pozostają nadrzędne.

## Obserwowalność
Raport końcowy: mode, observedSkillVersion, sourceSha (tylko FALLBACK), rzeczywisty wynik odczytu repozytorium docelowego i HEAD, próby zapisu, potwierdzone commity, testy, następne zadanie. Gdy nie wykonano próby repozytoryjnej mimo dostępnego narzędzia, raportuj INITIALIZATION_NOT_ADVANCED zamiast awarii GitHub. Sam odczyt instrukcji nie jest zadaniem merytorycznym. Gdy host nie daje możliwości wywołania, nie deklaruj wymuszenia ani automatycznego przełączenia do innej sesji.

## Krótkie polecenie do wklejenia przed właściwym zakresem harmonogramu
@GitHub AutoPilot @GitHub @Superpowers
VERBOSE 4, DEBUG 4.

Wykonaj pracę, nie raport samej inicjalizacji. Sprawdź raz dostępność natywnego github-batch-operator i narzędzi GitHub. Jeżeli rejestr umiejętności jest pusty, a GitHub działa, natychmiast odczytaj pełny SHA main repozytorium bartoszruta26-droid/github-autopilot i z tego SHA chatgpt-plugin/plugin.json oraz chatgpt-plugin/skills/github-batch-operator/SKILL.md z potrzebnymi referencjami. Jeżeli źródło nie jest dostępne, wykonaj bezpośrednio przez GitHub poniższy autoryzowany zakres, zgodnie z jego wymaganiami; oznacz DIRECT_GITHUB. Po odczycie instrukcji następną operacją ma być odczyt HEAD i właściwych plików repozytorium docelowego. Nie kończ na sprawdzaniu wtyczek. Wykonaj kolejne zadania sekwencyjnie, zapisuj i weryfikuj commity, profil DEFAULT-PROFILE-V1, jeśli brak jawnego celu. Raportuj NATIVE, FALLBACK lub DIRECT_GITHUB, rzeczywiste SHA, testy i blokady. Nie zmieniaj uprawnień, nie obchodź zgód i nie uruchamiaj dodatkowych sesji.

Zachowaj właściwy zakres projektu pod tym poleceniem. Wzmianka @ nie jest dowodem aktywacji. Szablon wymaga świadomej zgody na pracę bez natywnej umiejętności i na zaufane źródło zastępcze. Nie stanowi gwarancji udostępnienia narzędzi ani wykonania przez hosta.

## Pomocnik diagnostyczny
Autopilot.scheduled_start.scheduled_start_plan klasyfikuje niezależnie zaobserwowane fakty i wskazuje READ_FALLBACK_SOURCE, READ_TARGET, EXECUTE_NEXT_TASK lub STOP_DEPENDENT_WORK. Nie wykonuje tych operacji ani nie aktywuje wtyczki. DIRECT_GITHUB wymaga wyraźnej zgody na niezależny zakres oraz kompletnych instrukcji. startup_completion rozróżnia INITIALIZATION_NOT_ADVANCED, NO_VERIFIED_WORK, WORK_VERIFIED i BLOCKED. W sesji bez lokalnego Pythona stosuj reguły tekstowo, nie blokuj się na niedostępności pomocnika.

Domyślnie VERBOSE 4 i DEBUG 4; jawne poziomy 0–3 w istniejącym harmonogramie zachowują pierwszeństwo. Każdy komunikat, także końcowy, rozpoczyna 🤖 ([AP] w trybie ASCII). Raportuj chronologię rzeczywistych operacji z bezpiecznymi dowodami, statusami, próbami i następnym krokiem. Nie zamieniaj diagnostyki w przeszkodę rozpoczęcia pracy.

## Migracja starszych poleceń
Pomocnik `autopilot.schedule_prompt.plan_migration` przygotowuje lokalną propozycję zmiany znanego nagłówka harmonogramu, usuwa rozpoznane ograniczenie DEBUG i dodaje historyczny blok V2 GitHub-first oraz VERBOSE 3 / DEBUG 3. Ten jawny profil zachowuje kompatybilność; nowe polecenia mogą jawnie wskazywać 4 / 4. Nie zmieniaj samodzielnie aktywnych harmonogramów. Zachowuje pozostały tekst i odrzuca jawne niższe poziomy, powielone znaczniki oraz nierozpoznane nagłówki. Sprawdza SHA-256 wcześniej odczytanego polecenia; to nie jest blokada atomowa ani wywołanie platformy. Przed osobno autoryzowanym zapisem odczytaj aktualny tekst i porównaj diff, zachowaj zakres, daty i stan aktywności, po zapisie ponownie odczytaj. Prywatne polecenia nie trafiają do publicznego repozytorium. Migracja nie aktywuje natywnej wtyczki i nie nadaje uprawnień DIRECT_GITHUB.

## Dostęp niezaobserwowany a odmowa
Jeżeli dostęp GitHub do repozytorium docelowego nie został jeszcze sprawdzony, nie utożsamiaj tego z odmową. Przy niezależnie autoryzowanym odczycie metadanych wykonaj CHECK_TARGET_ACCESS: odczytaj metadane repozytorium, stan uprawnień i właściwy ref, bez zapisu. W pomocniku repo_access=None oznacza brak obserwacji, False oznacza brak potwierdzonego dostępu dla żądanej czynności; tylko None i jawne target_read_authorized=True pozwalają na próbę odczytu. Nie deklaruj NATIVE/FALLBACK ani gotowości do mutacji przed potwierdzeniem uprawnień. Po obserwacji przelicz plan. Odmowy, wymaganej zgody i braku narzędzia nie obchodź.

## Wariant AUTOPILOT-START-V3 — wykonanie przed raportem
Stosuj wyłącznie w harmonogramie, którego użytkownik wyraźnie autoryzował samowystarczalny zakres bez natywnej wtyczki. Pierwszą operacją jest rzeczywisty odczyt docelowego repozytorium i aktualnego HEAD, po sprawdzeniu niezbędnych uprawnień lub jako niezależnie autoryzowany odczyt kontrolny. Jeżeli NATIVE jest rzeczywiście dostępny, zastosuj go; jeżeli FALLBACK został już zweryfikowany, użyj go. W przeciwnym razie można wykonać autoryzowany, kompletny zakres jako DIRECT_GITHUB bez uzależniania rozpoczęcia od odczytu źródła zastępczego. Nie twierdź, że AutoPilot uruchomił się natywnie. Pomocnik scheduled_start_plan przyjmuje jawne direct_first=True; domyślny tryb pozostaje zgodny z V2. Brak uprawnień lub zgody nadal blokuje zależne operacje. Ponawiaj rzeczywiste błędy do trzech prób łącznie, jeżeli ponowienie jest dozwolone; nie ponawiaj samych wzmianek. Nie kopiuj prywatnych poleceń do repozytorium. Zapisany raport z samą inicjalizacją nie jest dowodem skuteczności przebiegu.

## EXECUTION-GATE-V4 — po odczycie docelowych plików
Jeżeli odczyt repozytorium i standardu się udał, lecz brak zweryfikowanej pracy, nie wracaj do rozpoznawania przy niezmienionym stanie. Następna czynność zależy od faktycznie ukończonego etapu: odczyt konkretnego pliku i potrzebnych źródeł → wartościowe opracowanie → kontrola i próba autoryzowanego zapisu → ponowny odczyt i SHA → kolejne zadanie. Długi rozdział dziel na spójne fragmenty robocze zgodnie ze standardem, bez obniżania kryteriów ukończenia i bez sztucznych commitów. Dla audytów tylko do odczytu wymagaj rzeczywistej analizy i sprawdzalnych ustaleń, nie zapisu repozytorium. Sam odczyt HEAD, PR, spisu treści lub standardu nie stanowi zadania merytorycznego. Gdy nie ma rzeczywistej blokady i nie ukończono żadnego zadania, kontynuuj pierwszą niewykonaną operację zamiast raportu. Jeżeli host rzeczywiście kończy możliwość działania, raportuj NO_VERIFIED_WORK / EXECUTION_NOT_ADVANCED wraz z ostatnią faktyczną operacją i pierwszym niewykonanym krokiem. Nie wymyślaj awarii, nie obchodź zgód ani ograniczeń hosta. Ta instrukcja nie wymusza działania środowiska harmonogramów.

Pomocnik `autopilot.scheduled_start.execution_gate` wskazuje pierwszą nieukończoną czynność na podstawie jawnego, faktycznie osiągniętego etapu. Rozróżnia odczyt metadanych i standardu, odczyt konkretnego pliku, opracowanie, kontrolę, próbę zapisu i uzgodnienie wyniku. Nie żąda zapisu dla audytu wyłącznie odczytowego, nie zastępuje potwierdzenia uprawnień, a brak zweryfikowanej pracy po wyczerpaniu czasu pozostaje NO_VERIFIED_WORK. Jest klasyfikatorem lokalnym, nie mechanizmem wymuszającym kolejne wywołania w ChatGPT. W harmonogramie bez Pythona stosuj reguły tekstowo.

## Spójność dowodów i migracji 0.39.4
WORK_VERIFIED wymaga trybu NATIVE, FALLBACK lub DIRECT_GITHUB, wykonalnego planu READ_TARGET / EXECUTE_NEXT_TASK, rzeczywistego odczytu docelowego i zweryfikowanych jednostek. PENDING i BLOCKED nie są trybami wykonawczymi. Przeciwny zestaw obserwacji wymaga uzgodnienia, nie raportu sukcesu. Migracja znanego polecenia zachowuje zarówno krótki nagłówek @GitHub AutoPilot @GitHub @Superpowers, jak i pełny z @Replit @Context7 oraz jawny wariant z dodatkowym @BrowserAct. Zachowuje LF lub CRLF nagłówka i nie zmienia treści zakresu poza rozpoznanymi regułami raportowania. Nieznane wtyczki w nagłówku wymagają przeglądu; nie zmienia samodzielnie harmonogramów ani nie nadaje uprawnień BrowserAct. Po rzeczywistym błędzie stosuj RETRY-0.39.4 w recovery.md i pomocnik operation_retry, jeśli dostępny. Nie powtarzaj samego odkrywania wtyczek ani nie wyliczaj prób z tekstowych wzmianek.

## Równoległe przebiegi
Stosuj concurrency.md. Każdy nowy przebieg otrzymuje odrębny stan, a wznowienie zachowuje sessionId, zakres, termin i dowody. Nie kopiuj kolejki innego harmonogramu ani nie zakładaj, że ta sama nazwa repozytorium oznacza tę samą sesję. Konflikt CAS nie jest awarią wtyczki.

## Dowody trybu 0.39.5
Raport NATIVE wymaga rzeczywiście odczytanej wersji skilla, bez przypisywania SHA źródła zastępczego. FALLBACK wymaga odczytanej wersji i pełnego niezmiennego SHA. DIRECT_GITHUB nie ma wersji skilla ani SHA źródła zastępczego. Powód i następna czynność muszą odpowiadać trybowi; PENDING nie oznacza EXECUTE_NEXT_TASK, BLOCKED oznacza STOP_DEPENDENT_WORK. Jeżeli plan wskazuje gotowość wykonania po odczycie celu, a obserwacja odczytu jest przecząca, uzgodnij stan. Lokalny startup_completion kontroluje spójność przekazanych danych, nie potwierdza samodzielnie autentyczności odczytu ani uprawnień. Zachowaj faktycznie zweryfikowane wcześniejsze jednostki przy częściowym zablokowaniu dalszej kolejki.


## EXECUTION-GATE-V5 — bramka raportu końcowego (regresja 0.39.x)

**NO_VERIFIED_WORK to wynik obserwacji, a nie przyczyna zakończenia.** Nie wysyłaj raportu końcowego tylko dlatego, że odczytano HEAD, audyt, indeks lub PR i licznik wynosi zero. Nie kończ też po pierwszej zweryfikowanej jednostce, jeżeli pozostaje autoryzowana praca.

Przed każdym raportem końcowym rozstrzygnij: czy ostatni etap został rzeczywiście wykonany, jaki jest następny krok, czy pozostał autoryzowany zakres, czy faktycznie wyczerpano budżet, czy istnieje udokumentowana blokada lub polecenie zatrzymania. Jeżeli budżet jest nieznany, odśwież obserwację zegara; brak pomiaru nie dowodzi limitu. Brak dowodu blokady wymaga jej sprawdzenia. Jeżeli blokada dotyczy tylko jednego zadania, wybierz niezależne, autoryzowane zadanie.

| Ostatni faktyczny etap | Następna czynność |
|---|---|
| Odczyt HEAD, metadanych i PR | Odczytaj wymagany standard lub audyt, jeżeli jeszcze nie odczytano |
| Standard lub audyt odczytany; brak konkretnego pliku | Wybierz niewykonane zadanie i odczytaj jego plik, testy oraz aktualną gałąź |
| Konkretny plik i potrzebny kontekst odczytane | Opracuj minimalną merytoryczną poprawkę |
| Poprawka opracowana | Sprawdź treść, zakres i wymagania testowe |
| Poprawka sprawdzona, zapis autoryzowany | Wykonaj rzeczywistą próbę zapisu |
| Próba zapisu wykonana | Uzgodnij wynik, odczytaj commit i plik, sprawdź wymagane CI |
| Jednostka zweryfikowana; pozostały zadania | Wybierz kolejną jednostkę |

Przy audycie wyłącznie odczytowym nie wymuszaj zapisu; zweryfikuj konkretne ustalenia. Nie twórz pustych commitów. Każdy krok ma dotyczyć aktualnej, właściwej gałęzi, nie zakładaj że historyczny błąd nadal istnieje. Nie zmieniaj kryteriów bezpieczeństwa projektu, wymaganych zgód ani limitu czasu.

Pomocnik `autopilot.scheduled_start.scheduled_run_decision` łączy klasyfikację startup_completion z execution_gate. Gdy reportAllowed=false, nextAction jest kolejnym zadaniem wykonawczym, nie raportem końcowym. Wynik observedOutcome pozostaje informacją historyczną. reportAllowed=true wymaga kompletnego zakresu, obserwowanego końca budżetu, udokumentowanego zatrzymania lub blokady; brak autoryzacji blokuje mutację. Wykonawca musi niezależnie potwierdzić obserwacje. Pomocnik nie steruje cyklem życia hosta.

### Samowystarczalny blok do polecenia harmonogramu

AUTOPILOT-START-V3 + EXECUTION-GATE-V5. Obowiązuje także w DIRECT_GITHUB bez odczytu skilla i bez Pythona: po udanym odczycie HEAD, audytu i PR przejdź do odczytu konkretnego pliku oraz testu pierwszego nieukończonego zadania. Uzgodnij stan gałęzi, przygotuj poprawkę, sprawdź ją, wykonaj autoryzowany zapis, odczytaj nowy SHA i wynik testów. Następnie wybierz kolejne zadanie. Brak natywnego AutoPilota lub opcjonalnej integracji nie zatrzymuje niezależnej, autoryzowanej pracy. NO_VERIFIED_WORK jest obserwacją; nie kończ przebiegu, jeśli istnieje bezpieczna następna operacja i host nadal ją umożliwia. Gdy zakończenie jest faktycznie konieczne, podaj ostatni wykonany etap, pierwszy niewykonany krok, konkretną przyczynę i dowód; jeżeli przyczyna nieznana, oznacz UNKNOWN. Zachowaj istniejący zakres, zgody, harmonogram, cel i budżet. Nie obiecuj nowego przebiegu ani ponowienia poza dostępną sesją.

Ten blok jest propozycją aktualizacji instrukcji istniejącego harmonogramu, nie jego zmianą przez sam commit. Faktyczne uruchomienie na docelowym hoście wymaga odrębnej obserwacji.


## V5.1 — dowody zakończenia i bezpieczna migracja V3

- `within_budget=False` bez `budget_evidence` nie uprawnia do TIME_END: odśwież rzeczywistą obserwację zegara i stałego terminu. Nie odnawiaj terminu po restarcie i nie przypisuj braku wykonania do niezmierzonego limitu.
- Wyczerpanie zakresu wymaga `scope_evidence` po rzeczywistej weryfikacji audytu i wszystkich objętych nim kandydatów na aktualnym SHA. Sam HEAD lub PR nie wystarczy. Gdy nie ma nowych zmian, ponieważ wszystkie autoryzowane zadania są już sprawdzone, raportuj SCOPE_EXHAUSTED z licznikiem 0; nie generuj pustych commitów. Brak dowodu = REVIEW_SCOPE. Nie deklaruj COMPLETE przy nieuzgodnionym zapisie.
- `pendingWrite` i `resumeAction` zachowują pierwszą niewykonaną czynność po zatrzymaniu. Są wskazówką do późniejszego, niezależnie autoryzowanego wznowienia, nie poleceniem automatycznego uruchomienia. Zapis o nieznanym skutku zawsze wymaga uzgodnienia zdalnego stanu przed ponowieniem. Niezależne zadanie musi dotyczyć rzeczywiście niezależnego zasobu i nie omijać globalnej odmowy dostępu.
- `autopilot.schedule_prompt.propose_v5_addendum` przygotowuje dokładną propozycję dopisania V5 do rozpoznanego nagłówka i znacznika AUTOPILOT-START-V3. Oryginalny tekst zakresu, poziomy raportowania, LF/CRLF, cele, zgody i terminy pozostają bajtowo identyczne. Niejednoznaczne, uszkodzone lub nieznane bloki wymagają ręcznego przeglądu. Ponowne zastosowanie identycznego dodatku jest idempotentne. Wymaga SHA-256 wcześniej odczytanego promptu i zwraca requiresAuthorization=true. To nie jest CAS ani zapis platformy; dopiero osobno autoryzowany odczyt, porównanie i zapis przez hosta może zmienić harmonogram.

## Rozróżnienie naprawy kodu od pisania treści
Stosuj code-repair-dispatch.md (CODE-REPAIR-DISPATCH-V1) przy audytach z autoryzowaną naprawą. Odczyt listy błędów i PR nie jest odczytem konkretnej funkcji. Po tych operacjach wybierz gotowy identyfikator i przejdź do właściwego źródła, następnie testu i poprawki; nie wymagaj opcjonalnego wykonawcy lokalnego, jeżeli bezpieczny zapis i wymagane CI są dostępne. W trybie DIRECT_GITHUB stosuj samowystarczalną procedurę tekstowo i nie deklaruj aktywacji skilla.

### V5.1 — nieuzgodniony zapis ma pierwszeństwo
Jeżeli istnieje nieuzgodniona próba zapisu w bieżącym ACTIVE, nie wybieraj innego zadania tylko dlatego, że oznaczono wcześniejsze zadanie jako zablokowane. Najpierw uzgodnij wynik zdalny w nadal autoryzowanym zakresie odczytu. Cofnięcie uprawnienia do zapisu nie nadaje prawa do kolejnej mutacji; odczyt uzgadniający wymaga osobnego rzeczywistego dostępu. Przy faktycznym zatrzymaniu, wyczerpaniu budżetu lub utracie dostępu zachowaj pendingWrite i resumeAction bez obietnicy wznowienia.

Gdy ACTIVE pozostaje nieuzgodniony, a zaobserwowano blokadę, rozróżnij jawnie dostęp do odczytu uzgadniającego: reconciliation_access=true pozwala uzgadniać w zakresie, false wymaga dowodu odmowy i zachowania punktu wznowienia, UNKNOWN wymaga przeglądu blokady. Nie ponawiaj niedostępnego odczytu ani nie pomijaj ACTIVE dla innej mutacji.

### Spójność decyzji inicjalizacyjnej
PENDING / CHECK_TARGET_ACCESS wymaga ACCESS_NOT_OBSERVED, a PENDING / READ_FALLBACK_SOURCE wymaga NO_VERIFIED_INSTRUCTION_SOURCE i dokładnych kanonicznych ścieżek źródła, manifestu oraz umiejętności. BLOCKED wymaga jednej z rzeczywistych przyczyn bootstrap: GITHUB_UNAVAILABLE, REPOSITORY_ACCESS_UNCONFIRMED, NO_VERIFIED_INSTRUCTION_SOURCE. Niespójna decyzja nie jest dowodem blokady lub wykonania; uzgodnij ją z aktualnymi obserwacjami. Weryfikacja struktury nie uwierzytelnia uprawnień ani hosta.
