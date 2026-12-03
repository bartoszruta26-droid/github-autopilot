# AI Development Center V2 — Julia → AutoPilot → Work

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
