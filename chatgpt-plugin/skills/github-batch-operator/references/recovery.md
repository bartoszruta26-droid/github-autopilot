# Odzyskiwanie

**HOST-EXECUTION-CONTRACT-V6:** przed wykonaniem stosuj aktualny kanoniczny kontrakt `host-execution-contract.md` z tego samego źródła instrukcji. Ma pierwszeństwo przed historycznymi domyślnymi poziomami i limitami CI; jawne ustawienia użytkownika i zapisany termin pozostają nadrzędne. Domyślnie VERBOSE 4 / DEBUG 4, CLOCK-PREFIX-V2, 45 min (jawny inny czas ma pierwszeństwo), do 480 s na jednostkę, trzy próby błędu; CI do 40 odczytów w granicach wspólnego terminu. Brak timera nie pozwala deklarować rzeczywistej pauzy.

Przy konflikcie odczytaj aktualny blob i uzgodnij zmiany. Przy nieznanym wyniku zapisu odczytaj HEAD i plik przed ponowieniem. Przy błędzie przejściowym ponów najwyżej dwa razy, respektując ograniczenia. Po trzech próbach bez postępu zmień strategię. Przy braku uprawnień nie obchodź blokady.

Jeżeli nie ma gotowego zadania, sprawdź zależności i wybierz niezależne zadanie z uzgodnionego zakresu. Nie powtarzaj odkrywania narzędzi, jeśli ich schematy są już dostępne. Nie przypisuj braku postępu limitom bez potwierdzenia.

## Klasyfikacja i decyzje
- 401/403: sprawdź komunikat; brak uprawnień blokuje zapis, natomiast potwierdzony rate limit wymaga respektowania czasu ponowienia.
- 409/422: sprawdź aktualny HEAD, blob i warunki operacji; nie ponawiaj identycznego zapisu bez uzgodnienia.
- Timeout, 5xx lub niejednoznaczna odpowiedź: najpierw sprawdź historię i treść docelową; jeśli zapis już nastąpił, zweryfikuj go zamiast tworzyć duplikat.
- Nieznana przyczyna: zachowaj komunikat i ostatni potwierdzony stan; nie deklaruj limitu hosta bez dowodu.
Po odzyskaniu stanu dokończ bieżące zadanie przed wyborem następnego. Nie uruchamiaj drugiego przebiegu.

## Kontrolowane oczekiwanie i cofnięcie
Przy przejściowej awarii ponów odczyt najwyżej dwa razy po pierwszej próbie (orientacyjnie po 5 i 15 sekundach), jeśli środowisko umożliwia rzeczywiste oczekiwanie. Respektuj Retry-After. Nie deklaruj odczekania bez wykonania. Przed ponowieniem niejednoznacznego zapisu sprawdź stan repozytorium. Przy regresji wróć do ostatniego zweryfikowanego zadania, sprawdź diff i napraw zmianę osobnym commitem; nie resetuj ani nie nadpisuj historii. Zmniejsz następny cel o jeden tylko przy potwierdzonym przeciążeniu lub regresji, nie przy samej awarii GitHub.

## Ochrona przed duplikatami 0.23
Operacja z niejednoznacznym wynikiem pozostaje ACTIVE lub VERIFY. Przed ponowieniem sprawdź aktualny HEAD, commit i oczekiwaną treść; dopiero gdy wykluczono istniejący skutek i ponownie odczytano blob SHA, rozważ ponowny zapis. Używaj stabilnego operationKey do wyszukiwania wcześniejszych dowodów, a nie jako automatycznego dowodu wykonania. Przy powtórzeniu wykrytym zdalnie przejdź do VERIFY_EXISTING i potwierdź kryteria akceptacji bez drugiego zapisu. Nie zmieniaj operationKey przy retriable błędzie. Nie udawaj transakcyjnej gwarancji exactly-once — repozytorium i checkpoint nie mają wspólnej atomowej blokady.

## Niezawodne odzyskiwanie 0.26
Najpierw odczytaj tożsamość repozytorium i gałęzi oraz aktualny HEAD. Nie odtwarzaj checkpointu innego projektu ani nie zmieniaj jego tożsamości podczas zapisu rewizji. Odrzuć powtórzone klucze JSON oraz niejednoznaczne operationKey w całym portfelu. Przy uszkodzeniu dokumentu zachowaj istniejący zapis; odtwórz stan z autoryzowanej historii i zweryfikowanych dowodów, a nie z domysłów. Zadania ACTIVE i VERIFY nie mogą mieć niedokończonych zależności; uzgodnij taki stan przed kontynuacją. Retry-After ma pierwszeństwo przed orientacyjnymi odstępami; jeśli oczekiwanie nie jest dostępne, raportuj blokadę albo wykonaj niezależne zadanie. Dwie ponowne próby po pierwszym wywołaniu to maksimum, nie obowiązek. Nie ponawiaj zapisu bez weryfikacji jego skutków.

## Naprawa CI 0.35
Stosuj ci-diagnostics.md przed zmianą kodu po błędzie CI. Potwierdź przyczynę i odtwórz błąd; nie osłabiaj testów. Awaria infrastruktury nie jest dowodem regresji. Przy ponowieniu respektuj uprawnienia i limit dwóch ponowień.

## RETRY-0.39.4 — decyzja po rzeczywistym błędzie
Zachowaj stały operationKey oraz liczbę faktycznie zakończonych niepowodzeniem prób tej operacji. Po pierwszej i drugiej próbie wolno ponowić przejściowy błąd odczytu, generowania, weryfikacji albo zapisu tylko w nadal autoryzowanym zakresie i przed terminem. Odkrywanie integracji według integration-retry.md pozostaje osobne; wzmianka @ nie jest próbą wywołania. Nie zeruj licznika przy zmianie strategii tej samej operacji.

| Obserwacja | Następna czynność |
|---|---|
| Odmowa lub wymagana zgoda | BLOCKED / AWAIT_CONFIRMATION; bez ponowienia |
| TIME_END | Zachowaj nierozstrzygnięte ACTIVE/VERIFY; bez nowej operacji |
| RATE_LIMIT | OBSERVE_RETRY_AFTER albo WAIT_RETRY_AFTER; respektuj ograniczenie również przed odczytem kontrolnym |
| Nieznany skutek zapisu | RECONCILE_WRITE: odczytaj historię, HEAD i plik, gdy dostęp i czas na to pozwalają |
| Istniejący skutek zapisu | VERIFY_EXISTING; bez drugiego zapisu |
| Potwierdzony brak skutku, konflikt lub nieaktualny HEAD/blob | REPLAN_WRITE; uzgodnij zakres i treść |
| Potwierdzony brak skutku, świeży HEAD/blob, błąd przejściowy | RETRY, maksymalnie do trzeciej rzeczywistej próby |
| Nieznana przyczyna lub błędne dane wejściowe | INSPECT / REVIEW_INPUT; nie powtarzaj w ciemno |
| Trzecie niepowodzenie | CHANGE_STRATEGY; nie planuj czwartej próby; nierozstrzygnięty zapis nadal wymaga uzgodnienia |

Pomocnik `autopilot.scheduled_start.operation_retry` zwraca jedną decyzję, attempts, nextAttempt, delaySeconds i reconcileRequired na podstawie niezależnie zaobserwowanych danych. nextAttempt to plan, nie wykonana próba. delaySeconds nie oznacza odczekania; przed rzeczywistym wywołaniem potwierdź wygaśnięcie ograniczenia, uprawnienia, termin i stan zapisu. Brak możliwości oczekiwania oznacza zachowanie stanu i wykonanie niezależnego dozwolonego zadania albo raport blokady. Pomocnik nie wykonuje sieci, nie aktywuje wtyczek i nie nadaje uprawnień.

Przy wznowieniu odzyskaj licznik attempts zapisany dla operationKey. Lokalna kontrola następnej rewizji odrzuca jego zmniejszenie, usunięcie lub podmianę klucza. Zdalny zapis nadal wymaga uzgodnienia z aktualnym blob SHA; nie zakładaj automatycznej blokady współbieżności.

## 0.39.5-4 — Watchdog
Stosuj references/watchdog.md po zaobserwowanym braku postępu, przy wznowieniu oraz przed ponowieniem. Brak postępu nie potwierdza braku skutku. Nie uruchamiaj ponownie Work ani nie resetuj budżetu. FAILED na gałęzi Work wymaga niezależnego uzgodnienia zakończenia i wszystkich skutków przed kolejną mutacją. W zwykłej pracy GitHub zachowaj istniejący operation_retry, świeży HEAD i blob oraz maksymalnie trzy rzeczywiste próby.

## AP-023 — ochrona lokalnego runnera
Runner zapisuje EXECUTOR_PENDING przed wywołaniem zewnętrznego wykonawcy i RECORDED po zapisaniu wyniku, synchronizuje JSON oraz katalog i odrzuca ponowne wykorzystanie katalogu z raportem lub checkpointem (STATE_RECONCILIATION_REQUIRED). Dotyczy również dry-run; nie resetuj ani nie usuwaj dowodów. Uzgodnij rzeczywisty Git HEAD i skutek, zachowaj stare pliki, dopiero potem użyj jawnie nowego namespace dla odrębnego przebiegu. Nie jest to automatyczny resume po awarii. Raport testów wykonawcy oznaczony jest UNVERIFIED_EXECUTOR_REPORT, a nie niezależnym dowodem. Pliki prywatnego stanu nie mogą być śledzone, dowiązane ani dostępne grupie lub innym użytkownikom. Ochrona jest lokalna, kooperacyjna; nie zabezpiecza przed niezaufanym procesem posiadającym te same uprawnienia.

## Priorytet uzgodnienia nieznanego zapisu
Nawet odpowiedź INVALID_INPUT nie dowodzi braku skutku zapisu. Gdy effect=UNKNOWN, zachowaj ACTIVE i RECONCILE_WRITE, jeśli dostęp, zgoda, termin oraz embargo dostawcy na to pozwalają. Dopiero po potwierdzonym ABSENT przejdź do REVIEW_INPUT; przy PRESENT zweryfikuj istniejący skutek. Nie zwiększaj licznika prób przy samym odczycie kontrolnym i nie wykonuj kolejnego zapisu bez uzgodnienia.

Po wyczerpaniu trzech rzeczywistych prób oraz potwierdzonym ABSENT nie proponuj REPLAN_WRITE dla tej samej operacji nawet przy konflikcie lub nieświeżym HEAD; wybierz CHANGE_STRATEGY bez następnego numeru próby. REVIEW_INPUT dla wadliwego wejścia jest analizą, nie zgodą na czwarty zapis. Nadal uzgadniaj UNKNOWN i weryfikuj PRESENT w granicach dostępu i budżetu; nie zeruj licznika pod pozorem zmiany strategii.


LIVENESS-RECOVERY-V2: stosuj kanoniczny kontrakt host-execution-contract.md. Odroczenie opcjonalnych integracji, kontrolowane odzyskiwanie DIRECT_GITHUB, izolacja awarii i prywatny skrót nie zastępują aktualnych uprawnień, niezależnej weryfikacji ani pełnego checkpointu. W lokalnym runnerze obserwuj faktyczne oczekiwanie; w Chat brak sterowania nie daje niezależnego timera.

## Trwałe embargo Retry-After (AP-004/007)
Po rzeczywiście zaobserwowanym liczbowym Retry-After utrwal w autoryzowanym lokalnym checkpoint opcjonalne retryAfter: observedAt, notBefore, evidenceId. Użyj record_retry_after z aktualną rewizją; zapisz z CAS i odczytaj kontrolnie. Jeżeli blokada dotyczy GitHub, nie próbuj zapisywać checkpointu w GitHub podczas embargo. Brak lokalnego magazynu oznacza niepotwierdzoną trwałość; zachowaj stan i raportuj ograniczenie. Nie zapisuj tokenów ani nagłówków autoryzacji. Nie usuwaj watermarku po wygaśnięciu i nie skracaj go przy wznowieniu; nowy dowód może wyłącznie przesunąć termin naprzód. Przed jakimkolwiek odczytem lub zapisem GitHub sprawdź świeży zegar, termin i zakres ograniczenia. Brak zegara: OBSERVE_CLOCK; cofnięcie: CLOCK_REGRESSED; przed terminem: WAIT_RETRY_AFTER. Oczekuj wyłącznie w granicach kanonicznego kontraktu host-execution-contract.md, bez resetu budżetu i dodatkowej sesji. Po terminie zachowaj pierwszeństwo uzgodnienia ACTIVE/VERIFY. Nieznany nagłówek wymaga OBSERVE_RETRY_AFTER, nie zgadywanego opóźnienia. To lokalny kontrakt i instrukcja, nie globalna blokada dostawcy ani aktywacja wykonawcy.

W portfelu repozytoriów GitHub obowiązujące retryAfter w dowolnym włączonym checkpoint blokuje konserwatywnie operacje całego portfela, również odczyty HEAD i uzgadnianie ACTIVE. Nie traktuj innego repozytorium jako dowodu odrębnego limitu dostawcy. Lokalne planery sprawdzają observed_at przed wyborem i rezerwacją; przy aktywnym embargo nie rozpoczynaj operacji GitHub. Nie oznacza to globalnej blokady innych sesji lub niezależnych dostawców. Współdzielony stan limitów wymaga osobnego, autoryzowanego transportu.

## AP-023 — tożsamość prywatnego katalogu runnera
Lokalny runner wymaga katalogu stanu należącego do bieżącego UID i bez uprawnień grupy/innych (0700). Po utworzeniu przypina identyfikator urządzenia i inode katalogu, ponownie sprawdza go po uzyskaniu blokady, przed pracą, po powrocie wykonawcy i przed zapisem stanu. Podmiana, zniknięcie lub utrata prywatności zatrzymuje dalsze commity/raportowanie do niebezpiecznej ścieżki; nie usuwaj istniejących danych, uzgodnij rzeczywisty stan. CI tworzy katalog z mode 0700. To kooperacyjna lokalna kontrola, nie izolacja niezaufanego procesu z tym samym UID ani gwarancja bezpiecznej ścieżki przy złośliwej równoczesnej modyfikacji systemu plików.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, cel czterech przebiegów, dalsze do pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.


LOCAL-RECOVERY-TELEMETRY-V1: przed lokalnym profile_recovery CLI emituj rzeczywistą obserwację czasu i plan, po wyniku oddzielne OK/ERR z nową obserwacją; nie ujawniaj operationKey ani treści wyjątku. Wspólny ObservedReporter oznacza przerwy ≥30 s również podczas inicjalizacji CLI i odzyskiwania. Odtworzenie commitu do VERIFY nie stanowi DONE ani nowego commitu; JSON wyniku pozostaje na stdout, telemetria na stderr. Nie twierdź, że raport podczas blokady był dostarczony.
