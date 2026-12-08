# Watchdog, Monitor i Recovery — 0.39.5-4

## Zakres
Watchdog jest kontrolą kooperacyjną przy kolejnych rzeczywistych odczytach, nie usługą działającą w tle. Nie tworzy harmonogramu, nie wymusza aktywacji wtyczki, nie gwarantuje następnej sesji ani automatycznego restartu. Do rzeczywistego harmonogramu potrzebny jest odrębny autoryzowany mechanizm hosta. Stosuj razem z recovery.md, ci-diagnostics.md, continuity.md, time-budget.md, portfolio-budget.md i julia-work-orchestration.md.

## Procedura każdego przebiegu
1. Odczytaj rzeczywisty zegar, autoryzowany zakres, HEAD, checkpoint i ostatni potwierdzony wynik. Przy wznowieniu zachowaj pierwotny termin, licznik prób, rezerwacje i operationKey. Odróżnij nowy przebieg od wznowienia starego.
2. Zachowuj prywatny stan: tożsamość zlecenia, rewizję, numer próby, ostatnią rzeczywistą obserwację i moment ostatniego zaobserwowanego postępu. Zapisuj stan z CAS. Za postęp uznawaj zmianę merytorycznego stanu, nowy zweryfikowany wynik albo rzeczywisty krok odzyskania; nie powtarzające się odczyty, puste komunikaty, ten sam receipt, upływ czasu czy sam przyrost rewizji.
3. Progi domyślne lokalnej referencji Work: DISPATCH_PENDING 120 s, RUNNING 600 s, VERIFY_PENDING 300 s. Są to progi diagnostyki od pierwszej wiarygodnej obserwacji albo ostatniego zaobserwowanego postępu; nie są limitami ChatGPT ani dowodem awarii. Zmieniaj progi tylko świadomie, uwzględniając czas zadania. Brak lub regres zegara nie uzasadnia ponowienia.
4. Przed każdym odczytem i działaniem sprawdź uprawnienie, budżet oraz rzeczywisty Retry-After. Przy aktywnej blokadzie dostawcy nie wykonuj nawet odczytu kontrolnego u tego dostawcy. Nie obchodź limitów przez zmianę konta, wtyczki albo nowy przebieg. Niezależne dozwolone prace mogą być wykonywane zgodnie z budżetem.
5. Przy braku postępu w pracy bezpośredniej rozróżnij: brak dostępu, wymagana zgoda, brak źródła, nieudany odczyt, nieudane generowanie, nieznany skutek zapisu, oczekiwanie CI, błąd testu i koniec budżetu. Zastosuj operation_retry z recovery.md oraz istniejący planer. Po timeout zapisu najpierw uzgodnij HEAD, blob, historię i treść. Nie duplikuj zapisu ani nie resetuj prób; najwyżej trzy rzeczywiste próby tej samej operacji w autoryzowanym zakresie. Nie nazywaj braku nowego commitu awarią hosta.
6. Przy stanie DISPATCH_PENDING bez Work ID wybierz odczyt stanu albo uzgodnienie skutku. Nie uruchamiaj drugiego Work na podstawie czasu. Ponowienie jest możliwe tylko według wcześniejszego protokołu, po niezależnie potwierdzonym braku skutku, aktualnej autoryzacji, świeżym HEAD i dopuszczeniu przez budżet.
7. RUNNING z Work ID: odczytaj ten sam rzeczywiście dostępny adapter; brak postępu wymaga diagnostyki, nie nowej delegacji. VERIFY_PENDING: sprawdź świeży HEAD, zakres, kryteria i CI, a przy braku postępu przeprowadź diagnostykę weryfikacji. Nie uznawaj samego upływu czasu ani statusu SUCCEEDED za sukces.
8. FAILED: zachowaj kwarantannę gałęzi do niezależnego potwierdzenia zakończenia wykonawcy i uzgodnienia wszystkich skutków, również częściowych. Dowód musi odpowiadać tożsamości zlecenia, Work ID, próbie i świeżemu HEAD. Nie zmieniaj FAILED na VERIFIED. Dopiero po uzgodnieniu wolno rozpocząć nowe, osobno autoryzowane zadanie; ponowienie starego nie następuje automatycznie.
9. HANDOFF_READY oznacza brak startu; AWAIT_PLATFORM_CONFIRMATION wymaga zgody; BLOCKED wymaga udokumentowanej przyczyny. TIME_END zachowuje stan, nie rozpoczyna nowej pracy. DRAIN pozwala na krótkie autoryzowane odczyty i zapis, ale nie nowe rozpoczęcia. Nie licz rozpoznania, samego checkpointu lub diagnostyki jako ukończonego celu merytorycznego.
10. Zapisz obserwacje i rzeczywiste wyniki, następny krok, przyczynę blokady i ostatni potwierdzony SHA. Przekazuj Julii tylko potrzebne podsumowanie, bez prywatnych identyfikatorów i surowych sekretów. Jeżeli nie ma dowodu wykonania, raportuj to wprost.

## Lokalna implementacja referencyjna
`autopilot.work_watchdog.inspect_work` przyjmuje zaufany rekord WorkStore (version, packet), observed_at, jawne authorized, poprzedni snapshot, opcjonalne progi, time_budget, reserve_seconds, rate_limited i retry_at (bezwzględny znacznik czasu ograniczenia). Zwraca action, reason, state, idleSeconds, stalled, snapshot i aktualną obserwację time. Snapshot wiąże skróty tożsamości, rekordu i znaczącego stanu oraz rewizję i licznik prób. Nie jest podpisem, nie jest dowodem autentyczności i musi pochodzić z prywatnego, zaufanego magazynu. Nie zastępuje niezależnej kontroli zewnętrznej.

`WorkCoordinator.diagnose` wymaga autoryzacji i dokładnej wersji zapisu, nie wywołuje adaptera. Współpracujący lokalny WorkStore odrzuca rezerwację bez poprawnej niezmiennej polityki weryfikacji. FAILED blokuje nową mutację tej samej gałęzi, dopóki `WorkStore.reconcile_failed` nie utrwali odrębnie uwierzytelnionego dowodu uzgodnienia. `WorkCoordinator.reconcile_failed` wymaga jawnego niezależnego weryfikatora i świeżego odczytu HEAD; nie uruchamia Work. Uzgodnienie jest zdarzeniem w historii, nie ukończeniem zadania. To ochrona lokalnych współpracujących wykonawców; zewnętrzne mutacje wymagają niezależnej kontroli HEAD i CAS.

## Przykład: kurs Moodle
Jeżeli zapis fragmentu rozdziału nie zwrócił wyniku, najpierw odczytaj rzeczywisty plik, HEAD i historię operationKey. Jeżeli fragment już istnieje, zweryfikuj źródła, treść, format oraz checkpoint zamiast pisać go drugi raz. Przy oczekującym CI nie zmieniaj tej samej gałęzi; wybierz niezależną dozwoloną pracę, jeżeli istnieje. Nie deklaruj ukończenia rozdziału na podstawie wygenerowanego tekstu ani samej długości. Kontynuuj po uzgodnieniu, w granicach pozostałego budżetu.

## Trwałość tożsamości wykonania i wyniku
Nowy snapshot Watchdoga zachowuje skróty powiązania Work ID, trasy i próby (boundDigest) oraz wyniku (resultDigest). Wyższa rewizja nie pozwala zastąpić, usunąć ani zmienić raz powiązanego wykonania lub SHA wyniku. Sprzeczność wymaga uzgodnienia z autorytatywnym magazynem; nie resetuj zegara postępu. Starszy snapshot bez obu pól można odczytać i uzupełnić na podstawie aktualnego zweryfikowanego rekordu, ale nie dowodzi on wcześniejszej ciągłości powiązania. Skróty nie uwierzytelniają hosta i nie są globalną blokadą.


LIVENESS-RECOVERY-V2: stosuj kanoniczny kontrakt host-execution-contract.md. Odroczenie opcjonalnych integracji, kontrolowane odzyskiwanie DIRECT_GITHUB, izolacja awarii i prywatny skrót nie zastępują aktualnych uprawnień, niezależnej weryfikacji ani pełnego checkpointu. W lokalnym runnerze obserwuj faktyczne oczekiwanie; w Chat brak sterowania nie daje niezależnego timera.


## LOCAL-WATCHDOG-ACTION-V1
Lokalny wykonawca POSIX mierzy rzeczywistym zegarem monotonicznym czas od uruchomienia, czas bez zaobserwowanego I/O oraz pozostały czas. Przy każdym obserwowanym heartbeat raportuje fazę ACTIVE/SLOW/WATCH/STALL/RECOVERY/CHECKPOINT/DEADLINE, nextAction i zaobserwowany UTC. I/O nie jest dowodem postępu merytorycznego. Upływ czasu bez I/O nie dowodzi awarii i nie uruchamia drugiego zadania. Twardy, pierwotny limit 480 s (lub krótszy wynikający z budżetu) działa niezależnie od aktywności strumieni; po przekroczeniu lokalny runner kończy kontrolowaną grupę procesu, raportuje obserwowany stan lidera, pozostawia obowiązek uzgodnienia skutków przed ponowieniem. Brak potwierdzenia zakończenia oznacza kwarantannę. Nie deklaruj zakończenia wszystkich potomków. Zbyt wolny callback raportowania nie pozwala zaakceptować wyniku po deadline. Nie jest to niezależny timer ani kontrola procesu hosta ChatGPT; podczas blokującego callbacku obserwacje mogą być opóźnione.


## DURABLE-WATCHDOG-TICK-V2
Lokalny WorkStore zapisuje snapshot Watchdoga, oryginalny budżet i zaobserwowany embargo w jednej transakcji przy dokładnej wersji zlecenia. Restart nie zeruje czasu bez postępu ani nie usuwa aktywnej blokady dostawcy. Nieznane embargo pozostaje blokadą do wiarygodnej obserwacji. WorkCoordinator.watchdog_tick wykonuje jedną obserwację z faktycznego callbacku zegara; jawne poll_bound=True oraz osobna autoryzacja pozwalają odczytać istniejący powiązany Work ID po ponownej bramce czasu i embargo. Odczyt nie oznacza launch, retry, merge ani niezależnej akceptacji wyniku. Stan VERIFY_PENDING wymaga niezależnego dowodu. To lokalny komponent wywoływany przez rzeczywiście dostępnego wykonawcę, nie proces w tle ChatGPT. Trwałe przechowywanie nie stanowi globalnej blokady dostawcy.


DEFAULT-TIME-45-V2 / COMMIT-480-V1 / REPEAT-UNTIL-DEADLINE-V2: nowe sesje domyślnie 45 min (2700 s), do 480 s na commit, przebieg naprawczy, następnie jedna aktywna wersja × 12 prac × 12 zadań × do 12 commitów na zadanie. Cztery przebiegi to cel planowania, nie powód zakończenia: kontynuuj w tym samym autoryzowanym wykonawcy po trwałej weryfikacji, dopóki istnieje gotowa praca i pozostaje czas; bez resetu deadline, bez nowej sesji ani wiadomości użytkownika. Zachowaj starsze zapisane budżety i okna oraz jawne limity. VERBOSE 4 / DEBUG 4, kolorowe nagłówki, świeże znaczniki czasu, zapis i odczyt każdego commitu.


SINGLE-VERSION-V1 / COMMIT-12-V1: w każdym nowym przebiegu rozwojowym wybieraj jedną najwcześniejszą niedokończoną wersję roadmapy. Nie przechodź do następnej, dopóki bieżąca zawiera niezweryfikowane zadania; wyczerpanie okna 12 prac lub 12 zadań na pracę oznacza następny przebieg tej samej wersji. Po potwierdzeniu wszystkich zadań DONE przejdź w kolejnym przebiegu do następnej wersji. Do 12 merytorycznych commitów na zadanie w każdym przebiegu, cel czterech przebiegów, dalsze do pierwotnego deadline. Pierwszy przebieg naprawczy i jego konieczne zależności pozostają nadrzędne. Zachowuj istniejące okna i jawne limity; blokada nie oznacza ukończenia.


## LOCAL-WATCHDOG-TELEMETRY-V2
Lokalne ścieżki runner oraz profile_runner stosują ten sam renderer zdarzeń wykonawcy. Zachowuj observedAt zdarzenia (nie późniejszą godzinę callbacku); brak obserwacji oznacz TIME_UNKNOWN. Przekazuj watchdogPhase, quietSeconds, remainingSeconds i nextAction również przy niestandardowym report. WAIT_INTENT oznacza zamiar oczekiwania na wykonawcę, WAIT obserwację procesu, nie dowód pauzy modelu ani postępu; WAIT_END nie potwierdza skutku w repozytorium. Faktyczna pauza CI pozostaje odrębnym zdarzeniem. Nie ujawniaj wyjścia dziecka ani nie interpretuj braku I/O jako ukrytego namysłu modelu.


## COOPERATIVE-WAIT-10-V2
`live_clock.wait_heartbeat` domyślnie emituje jeden znacznik przy rzeczywistej obserwacji po 10 s od ostatniej potwierdzonej emisji; zwykły znacznik czasu nadal ma 60 s. Jawny interwał zachowaj. Raportuj idleSeconds, idleLimitReached, plannedWait i failureProven=False. Jawny krótszy limit diagnostyczny 1–480 s jest odrębny od terminu wykonania, nie upoważnia do anulowania ani ponowienia. Zaplanowaną pauzę oznacz oddzielnie od nieznanego stanu transportu, nie skracaj Retry-After. Brak postępu, brak emisji i cisza procesu nie są dowodem namysłu modelu. Po odzyskaniu sterowania nie odtwarzaj historycznych znaczników.


## LOCAL-WATCHDOG-ADMISSION-V1
Przekroczenie terminu podczas raportowania WAIT_INTENT przed wywołaniem Popen oznacza ADMISSION_EXPIRED / NOT_STARTED; raportuj rzeczywisty czas, nie uruchamiaj procesu. Jeżeli istnieje już ACTIVE po stronie wywołującej, uzgodnij jego trwały stan przed kolejną próbą. Wyjątek z samego Popen oznacza LAUNCH_FAILED / LAUNCH_UNCONFIRMED i wymaga uzgodnienia, nie dowodzi braku skutku. Błąd wtórnego raportowania nie maskuje pierwotnego wyjątku. Nie ujawniaj ścieżek, argumentów ani treści wyjątków w telemetrii.


## LOCAL-GIT-TIMEOUT-V1
W lokalnym runnerze każde wywołanie Git przez wspólny helper ma ograniczony timeout (domyślnie 60 s); commit jest dodatkowo ograniczony rzeczywistą pozostałością przyjętego monotonicznego budżetu jednostki, maksymalnie 480 s. Timeout Git oznacza nieznany skutek i wymaga uzgodnienia HEAD, indeksu, worktree i ACTIVE przed kolejną mutacją. Nie powtarzaj commitu, nie ujawniaj argumentów ani wyjścia dziecka. Limit subprocess nie gwarantuje zakończenia wszystkich potomków/hooków ani dokładnego limitu całej sesji; nadal wymagane są niezależne bramki budżetu i checkpointu.

### Lokalne komunikaty przed weryfikacją runnera

Lokalny runner zapisuje na stderr obserwowane przejścia `VERIFY`: po zakończeniu wykonawcy i przed odczytem stanu gałęzi, przed sprawdzeniem zmian do commitu oraz bezpośrednio przed pierwszym odczytem wymaganych kontroli CI. Znacznik `ACTIVE` oznacza rozpoczęcie etapu, nie pauzę i nie pozytywny wynik. Pauzy CI mają nadal oddzielne zdarzenia `WAIT_INTENT`, `WAIT`, `WAIT_END`; cisza wewnątrz synchronicznego wywołania nie jest dowodem działania niezależnego watchdog. Nie wpływa to na terminy, próby, uprawnienia ani warunek zakończenia. Stdout pozostaje przeznaczone dla raportu maszynowego. Jeżeli lokalny stderr jest zamknięty lub zapis nie działa, nie przerywamy weryfikacji ani nie zastępujemy wyniku komunikatem o sukcesie.

Te same zasady transportu stderr obowiązują dla lokalnych zdarzeń oczekiwania na CI i wykonawcę. Zamknięty lub zerwany strumień nie przerywa odczytu ani nie zmienia stanu pauzy; przy dostępnym strumieniu znaczniki zachowują dotychczasową treść i czas. Nie potwierdza to dostawy w Chat/Work.

Jeżeli lokalny stderr ma kodowanie bez obsługi wszystkich znaków, runner wybiera przed zapisem nagłówek bez emoji i zapisuje nieobsługiwane znaki treści w postaci sekwencji zastępczych. Zachowuje ten sam znacznik czasu i status. Nie powtarza wysyłki po błędzie strumienia.

Jeżeli lokalny adapter przyjmuje zapis, ale nie obsługuje sprawdzenia terminala, runner zapisuje dwuwierszowy komunikat bez kolorów. Brak terminala nie zmienia statusu ani czasu zdarzenia.

Jeżeli odczyt metadanych kodowania zgłosi błąd lub brak implementacji albo adapter poda nierozpoznane kodowanie, runner zachowuje status i czas w formacie ASCII i podejmuje jedną próbę zapisu. Nie zmienia to stanu CI ani statusu dostawy do hosta.

### Lokalny adapter tylko do zapisu

Lokalna diagnostyka przekazuje nagłówek ze znacznikiem czasu, szczegóły i końcowy LF w jednym wywołaniu `write`. Jeśli adapter udostępnia `flush`, runner go wywołuje jednokrotnie. Brak `flush` nie przerywa weryfikacji. Jeśli adapter nie ujawnia kodowania, nagłówek i treść są przekazywane w zapisie ASCII, przed pierwszą próbą zapisu. Jedno wywołanie nie gwarantuje dostawy, atomowości transportu ani odświeżenia interfejsu Chat; nie ponawiaj częściowo zapisanego komunikatu i nie wyciągaj z niego wniosków o wyniku CI.

Jawne `ascii_only` obejmuje również treść drugiego wiersza; znaki spoza ASCII są zapisywane jako sekwencje zastępcze, a znacznik czasu i status pozostają bez zmian. Nie oznacza to potwierdzenia dostawy.

Gdy zegar nie zwróci obserwacji podczas przygotowania lokalnego komunikatu `VERIFY`, runner podaje `TIME_UNKNOWN`. To dotyczy tylko tej próby odczytu do raportu; nie pozwala zastąpić zegara budżetu ani obliczyć czasu oczekiwania.

Opcjonalne metody `isatty` i `flush` adaptera mogą jawnie zgłaszać brak implementacji. Lokalny runner wtedy wysyła zwykły tekst bez kolorów lub kończy po pojedynczym zapisie bez wymuszania odświeżenia. Nie zmienia to stanu weryfikacji ani nie potwierdza dostawy.

Gdy domyślna strefa nie ma danych lub plik strefy jest nieczytelny albo nieprawidłowy, znacznik używa zaobserwowanego UTC. Nie podstawia czasu planowanego i nie zmienia terminu budżetu; błąd innej, jawnie podanej strefy pozostaje błędem.

Gdy adapter nie udostępnia zapisu albo odczyt lub wywołanie metody zapisu zgłasza brak implementacji, runner nie ponawia wysyłki i nie przerywa weryfikacji. Nie uznaje komunikatu za dostarczony ani nie zmienia wyniku CI.

Gdy zdarzenie lokalnego oczekiwania CI nie ma zaobserwowanego czasu, runner zachowuje status i używa `TIME_UNKNOWN` w nagłówku. Zaplanowany `nextCheckAt` pozostaje odrębnym polem w treści; nie zastępuje obserwacji ani nie potwierdza wyniku CI.

If a CI diagnostic has no next check scheduled, keep its observed timestamp and phase, and omit `nextCheckAt` instead of dropping the line or inventing a schedule.

If a host supplies a timer callback that declares it is not implemented, checkpoint `PENDING_CI` with `TIMER_UNAVAILABLE` while budget remains. Preserve the observed time and original hold; do not emit a wait-end marker or read CI again early.

If the host wait reporter is unavailable or rejects an event as invalid, checkpoint `PENDING_CI` with `WAIT_REPORT_FAILED` while budget remains. Keep the original hold and a fresh observation of the clock. Do not retry the telemetry callback, simulate a pause, or read CI before the hold expires.

If the supplied clock callback reports that it is not implemented, checkpoint `PENDING_CI` with `CLOCK_READ_FAILED`. Do not calculate an observation time from stale data or retry CI. Anchor any pending `Retry-After` delay to the first trustworthy clock observation after resumption.

If the executor explicitly does not implement its checkpoint writer, treat that as a checkpoint write failure, not a GitHub observation failure. Do not start a read whose checkpoint was not saved, or continue to wait or poll after an unrecorded rate-limit response. The previous checkpoint is not evidence that the new state was recorded.

If an injected ref or CI reader explicitly reports that it is not implemented, record `PENDING_CI` with `REF_READER_UNAVAILABLE` or `CI_OBSERVER_UNAVAILABLE` while budget remains. Preserve the observed time and original deadline; do not retry an absent capability or accept CI evidence without the final ref read. If the read exhausts the original budget, persist that outcome instead.

Keep newly observed workflow rows provisional until the closing ref check confirms the same source identity within the original time budget. If that check cannot complete, the ref moved, or the budget expired, retain the previous verified rows, if any; do not write new PASS rows into the checkpoint.

An incomplete head/tree response is invalid evidence, not proof that the ref moved. Preserve `PENDING_CI` and `INVALID_OBSERVATION` within the original budget; record `REF_CHANGED` only for an observed, distinct full identity.

If a validated CI checkpoint already records an observation at or beyond the original deadline, preserve `PENDING_CI / TIME_END` on re-entry. Do not query the clock or provider again, emit a new wait observation, or anchor a saved delay to an old timestamp. Keep the existing observation and checkpoint evidence.

Jeżeli `ObservedReporter` otrzyma niepoprawny znacznik czasu wyłącznie do prezentacji, przekazuje zdarzenie z `TIME_UNKNOWN` i oznaczeniem `reportObservationClock=INVALID`, bez ujawniania surowej wartości. Nie przesuwa poprzedniej wiarygodnej obserwacji. Nie dotyczy to walidacji zegara budżetu, a błąd samego odbiorcy raportu nadal jest przekazywany wyżej.

A malformed fresh clock sample supplied to the cooperative run or wait heartbeat yields
`TIME_UNKNOWN` and `freshClock=INVALID`, with no heartbeat marker or confirmed
failure. The previous trusted observation is retained; saved timestamps and the
command budget remain subject to their own strict validation.
