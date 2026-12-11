# Wybór następnego zadania 0.32 — inspiracja AgentSys

1. Odczytaj autoryzowany checkpoint i aktualny pełny HEAD. Brak aktualnego HEAD oznacza OBSERVE_HEAD; rozbieżność RECONCILE_HEAD. Zweryfikuj zakres i uprawnienia. Nie wnioskuj z samego rankingu o zgodzie na zapis.
2. Najpierw odzyskaj ACTIVE, potem zweryfikuj VERIFY. Przed nową mutacją sprawdź READY, którego operationKey ma niezależnie potwierdzony zdalny skutek i spełnione zależności: VERIFY_EXISTING, nie drugi zapis. W przypadku niepewności stosuj recovery.md. Nie zmieniaj statusu na DONE bez kryteriów i dowodów.
3. Wybierz wyłącznie READY o spełnionych zależnościach lokalnych. Zadania z zależnościami zewnętrznymi obsługuj przez multi-repo.md, nie przez planer pojedynczego repozytorium. Weryfikuj aktualność dowodów. Brak uprawnień lub zasobów blokuje zależne zadanie; nie omijaj blokady punktacją.
4. Zapisz opcjonalne pola: priority 0–100 (jawne priorytety użytkownika mają pierwszeństwo, domyślnie 50), impact 0–100 (uzasadniona ocena wpływu, domyślnie 50), effort 1–100 (szacunek względnego nakładu, domyślnie 1; nie minuty ani tokeny). Nie zmieniaj jawnych priorytetów bez zgody. Zachowaj uzasadnienie szacunków w kryteriach lub notatkach.
5. Sortuj według malejącego priority, malejącej liczby zadań READY bez zewnętrznych zależności, którym brakuje wyłącznie tego zadania, malejącego impact, rosnącego effort i stabilnego ID. Jest to heurystyka, nie gwarancja optymalnego planu; aktualizuj szacunki po nowych dowodach. Nie preferuj sztucznie małych commitów dla statystyk.
6. Wybierz jedną operację, wykonaj i zweryfikuj, zachowaj checkpoint i przejdź do kolejnej. Jeżeli wszystko DONE, raportuj COMPLETE; jeżeli nie ma gotowego zadania, raportuj BLOCKED z konkretnymi zależnościami. W portfelu repozytoriów zachowaj dotychczasowe zasady rotacji i jedno ACTIVE globalnie.

Pomocnik autopilot.next_task.choose_next jest czystym planerem lokalnym; nie pobiera HEAD ani zgód, nie uruchamia narzędzi i nie modyfikuje checkpointu. W ChatGPT stosuj procedurę z rzeczywistymi obserwacjami. Inspiracja: https://github.com/agent-sh/agentsys — bez kopiowania kodu.

Po trzech rzeczywistych nieudanych próbach tego samego zadania z utrwalonym attempts >= 3 nie wybieraj go do nowego EXECUTE. Nadal uzgadniaj ACTIVE, VERIFY i znany skutek VERIFY_EXISTING. Wybierz inne kwalifikujące się zadanie; jeśli ich brak, zgłoś BLOCKED i zaplanuj odrębne rozwiązanie bez resetowania licznika. Starsze zadania bez attempts zachowują domyślną wartość 0.

## 0.39.5 — brak zasobów
Przekaż potwierdzone identyfikatory zadań blokowanych przez bieżące braki zasobów lub uprawnień jako blocked_tasks. Nie wybieraj ich do nowego EXECUTE ani nie zwiększaj punktacji za odblokowanie takiego zadania. Zachowaj uzgadnianie ACTIVE, VERIFY i znanego skutku VERIFY_EXISTING. Nie zmieniaj trwale stanu kolejki bez uzasadnienia; odśwież obserwacje przy zmianie warunków. Kontynuuj niezależne zadania.

## 0.39.5 — starsze snapshoty z dowodem zapisu
READY lub BLOCKED z zapisanym commitSha jest obowiązkiem odzyskania VERIFY_REMOTE przed nową mutacją, a nie gotową jednostką wykonania. Zapisany SHA wymaga niezależnego potwierdzenia, nie oznacza DONE.

## 0.39.5 — potwierdzony skutek BLOCKED
Zadanie BLOCKED z niezależnie potwierdzonym operationKey i spełnionymi zależnościami wymaga VERIFY_EXISTING przed nowym zapisem w tej gałęzi, także po wyczerpaniu prób. Nie wykonuj ponownie BLOCKED, nie oznaczaj DONE bez dowodów i nie pomijaj zależności. W portfelu brak świeżego HEAD źródła zależności wstrzymuje nowy zapis tej gałęzi, ale nie niezależnych projektów.

## 0.43.3-6.15 — wybór pojedynczego zadania
Dla ACTIVE, VERIFY_REMOTE oraz VERIFY_EXISTING zachowaj pierwszeństwo uzgadniania i wybór najmniejszego stabilnego ID. Lokalna implementacja wybiera minimum bez pełnego sortowania; nie oznacza to zmiany kolejności ani pomijania walidacji. Zależności i blokady nadal obowiązują, a wynik planera nie jest potwierdzeniem wykonania.
