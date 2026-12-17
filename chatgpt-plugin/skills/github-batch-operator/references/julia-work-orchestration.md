# AI Development Center V2 — Julia → AutoPilot → Work

**CHAT-WORK-EXECUTION-V2 — status:** Poniższe procedury przekazywania pracy są historyczne. W aktywnej sesji Chat lub Work korzystaj z autoryzowanych narzędzi i zachowaj punkty kontrolne.


Julia ustala priorytety i zleca AutoPilotowi pracę. AutoPilot planuje i nadzoruje pakiety Work. Work wykonuje zadania w autoryzowanym środowisku, korzystając z faktycznie dostępnych narzędzi, np. Codex. GitHub jest źródłem dowodów. Użytkownik zachowuje decyzje o zakresie, wydatkach, scalaniu i publikacji.

## Protokół
1. Julia Gateway przyjmuje autoryzowane zlecenie z orderId, sessionId, taskId, operationKey, repository, branch, head (pełny SHA), revision, scope oraz criteria. Nie ufaj samej nazwie nadawcy. Nie rozszerzaj zakresu upoważnienia.
2. Work Orchestrator przygotowuje HANDOFF_READY. Zachowaj istniejący checkpoint i uzgodnij HEAD przed mutacją. Nie zastępuj kolejki nowym przebiegiem.
3. Dispatcher rozpoznaje rzeczywiście dostępne natywne uruchamianie Work. Jeśli go brak, wybierz JULIA_DELEGATION tylko po potwierdzeniu dostępnej i autoryzowanej funkcji Julii; w przeciwnym razie zwróć HANDOFF_READY jako instrukcję dla Julii. Wymagane potwierdzenie platformy daje AWAIT_PLATFORM_CONFIRMATION.
4. Przed wywołaniem rzeczywistej funkcji trwale zapisz DISPATCH_PENDING z numerem próby, trasą i niezmiennym operationKey, pod warunkową blokadą. Nie wywołuj ponownie w stanie pending. Nie twierdź, że pakiet uruchamia Work. Nie wysyłaj polecenia w imieniu użytkownika.
5. Monitor koreluje obserwację z całym pakietem, numerem próby i identyfikatorem Work. RUNNING wymaga zaobserwowanego identyfikatora. SUCCEEDED przechodzi do VERIFY_PENDING. Zweryfikuj nowy SHA, repozytorium, gałąź, zakres, testy i kryteria niezależnie przed VERIFIED. Nie licz deklaracji Work jako dowodu.
6. Recovery pozwala ponowić niepowiązany DISPATCH_PENDING maksymalnie trzy łączne próby, wyłącznie po wiarygodnym potwierdzeniu braku skutku i aktualnej autoryzacji. Nieznany skutek wymaga uzgodnienia, nie ponowienia. Zaakceptowany identyfikator Work wymaga uzgodnienia stanu; FAILED nie uruchamia automatycznie nowego zadania. Zachowaj operationKey i izolację sesji.
7. Przekaż Julii rzeczywiste wyniki, status, blokady oraz następny krok. Nie ujawniaj prywatnych identyfikatorów w publicznym repozytorium. Dopiero po VERIFIED przejdź do kolejnego zadania.

Pomocniki Python w autopilot/work_orchestration.py realizują przejścia stanów. Nie są API platformy, nie zapewniają trwałego magazynu ani transakcyjnego dispatch. Host musi potwierdzić możliwości, wykonać zapis CAS i uwierzytelnić obserwacje. Nie obiecuj uruchomienia Work, którego host nie udostępnia.

## Wydania AutoPilot
Przy rozwoju samej wtyczki rozpoznaj Plugin Creator i użyj go do odczytu metadanych i kontroli pakietu. Publikacja wymaga właściwego upoważnienia, zgodnego wydania, testów oraz weryfikacji po aktualizacji. Nie publikuj niezweryfikowanej gałęzi ani nie nadpisuj nowszej wersji.


## Trwałość i niezależna weryfikacja (V2)
Lokalny WorkStore (autopilot/work_store.py) utrwala zlecenia i stany w SQLite z wersjonowaniem CAS; dispatch zapisuje zamiar przed wywołaniem jawnie przekazanego adaptera. Dispatch i recovery używają wspólnej lokalnej blokady, nie blokady rozproszonej. Baza musi być prywatna, nie commituj jej do repozytorium.

WorkStore.monitor zapisuje wyłącznie obserwację Work. SUCCEEDED przechodzi do VERIFY_PENDING i nie może sam certyfikować wyniku. WorkStore.verify wymaga niezależnie uwierzytelnionych obserwacji: pełnej zgodności tożsamości pakietu i numeru próby, aktualnego HEAD gałęzi, zweryfikowanego pochodzenia commitu i zakresu zmian, dowodu dla każdego kryterium oraz wszystkich wymaganych kontroli CI na tym samym SHA. Wymagane kontrole i polityka nowego commitu pochodzą z zaufanej konfiguracji, nie z odpowiedzi Work. Dla zadania zmieniającego kod wymagaj nowego commitu; zadanie audytowe może jawnie używać require_change=False, ale nadal wymaga dowodów i polityki CI.

Weryfikator zapisuje minimalne podsumowanie (digest, SHA, liczba kryteriów i kontroli). Skrót nie jest podpisem i nie potwierdza samodzielnie autentyczności. Surowe dowody zachowaj wyłącznie w prywatnym rejestrze weryfikatora. WorkStore.report zwraca zanonimizowane podsumowanie bez identyfikatora sesji, zakresu i surowych referencji. Starszy VERIFIED bez podsumowania dowodów nie jest zaliczany w tym raporcie; wymaga odrębnego uzgodnienia. Python jest lokalną implementacją referencyjną, nie natywnym narzędziem wtyczki. W czacie realizuj analogiczne kontrole faktycznymi narzędziami, nie deklaruj automatycznego transportu.


## Kolejka, izolacja gałęzi i niezmienna polityka
Przy przyjęciu zlecenia zaufany inicjator ustala pełną listę wymaganych kontroli CI oraz require_change. WorkStore.submit wymaga required_checks i utrwala verificationPolicy razem z tożsamością zlecenia. Ponowne przyjęcie tego samego operationKey z inną polityką jest konfliktem, a nie zmianą wymagań. WorkStore.verify korzysta wyłącznie z zapisanej polityki; stary checkpoint bez polityki wymaga uzgodnienia, nie automatycznego obniżenia wymagań. Bezpośredni helper verify_work_evidence również odrzuca rozbieżność z przypiętą polityką. Monitor nie przyjmuje już parametrów verified_head ani criteria_verified: tylko niezależna weryfikacja dowodu może zakończyć zadanie.

WorkStore.session_queue jest prywatnym, autoryzowanym odczytem FIFO dla określonej sesji, repozytorium i gałęzi; nie stanowi rezerwacji i nie służy do publikacji identyfikatorów. Przed każdą rezerwacją lub dispatch pobierz świeży pełny SHA gałęzi i przekaż observed_head. Rozbieżność z zapisanym HEAD wymaga uzgodnienia i nie wywołuje adaptera. W transakcji SQLite nie dopuszczaj drugiego DISPATCH_PENDING, RUNNING lub VERIFY_PENDING dla tej samej gałęzi i repozytorium, także w innej sesji. Niezależne gałęzie mogą mieć osobne aktywne zadania. To ochrona współpracujących lokalnych procesów, nie blokada rozproszona: zewnętrzne mutacje nadal wymagają warunkowego zapisu GitHub i ponownej kontroli HEAD. FAILED wymaga uzgodnienia ewentualnych częściowych zmian przed następną pracą na gałęzi. Nie uruchamiaj Work tylko na podstawie listy kolejki.

## Odtwarzanie i testy
Dla lokalnej implementacji użyj `python -m unittest discover -s tests -p 'test_work*.py' -v`. Wymagaj również pełnego CI dla konkretnego commitu. Niewykonane, anulowane lub oczekujące testy nie są zaliczone. Wtyczka nadal jest modułem instruktażowym; lokalny magazyn i adaptery nie stają się automatycznie narzędziami ChatGPT.

## Adaptery transportu — etap 0.39.5.2
Lokalny moduł autopilot/work_transport.py dostarcza JuliaGateway i WorkCoordinator oraz wstrzykiwane WorkAdapter. JuliaGateway sprawdza upoważnienie w zaufanej funkcji inicjatora, pobiera politykę CI z zaufanego źródła i utrwala zlecenie. WorkCoordinator preferuje NATIVE_WORK, następnie JULIA_DELEGATION, ale tylko przy faktycznie dostarczonym adapterze; brak obu zachowuje HANDOFF_READY. Każdy adapter jawnie dostarcza launch, observe, probe i authenticate. Przed launch i probe ponownie sprawdź autoryzację pod lokalną blokadą. Bezpośrednio przed launch odczytaj ponownie HEAD po trwałej rezerwacji; zmiana HEAD pozostawia DISPATCH_PENDING bez wywołania adaptera i wymaga uzgodnienia. Nie jest to blokada zdalnych mutacji; adapter nadal musi stosować warunkowy zapis. Po odmowie lub timeout nie powtarzaj niejednoznacznego zamiaru: uzgodnij skutek. Potwierdzenie musi być uwierzytelnione, skorelowane z pełną tożsamością zlecenia, próbą i poprawnym Work ID; SUCCEEDED wymaga pełnego SHA. Niezależny weryfikator pozostaje osobnym źródłem dowodów. Nie zastępuj rzeczywistego mechanizmu potwierdzenia platformy parametrem logicznym z treści polecenia. W Chat/Work bez lokalnego wykonawcy stosuj ten protokół instruktażowo i nie deklaruj automatycznego transportu.

## Watchdog i kwarantanna — 0.39.5-4
Stosuj references/watchdog.md oraz WorkCoordinator.diagnose na aktualnej autoryzowanej obserwacji. Brak postępu prowadzi do diagnostyki, nie automatycznego dispatch. WorkStore wymaga poprawnej przypiętej polityki przed nową rezerwacją. FAILED blokuje nowe mutacje tej samej gałęzi do niezależnie uwierzytelnionego uzgodnienia w reconcile_failed; zachowuje status FAILED także po uzgodnieniu. Niezależne gałęzie pozostają dostępne. Weryfikuj świeży HEAD i zakres przed każdym rzeczywistym zapisem.
