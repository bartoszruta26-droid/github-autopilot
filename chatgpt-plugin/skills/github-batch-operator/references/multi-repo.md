# Koordynacja repozytoriów
Pracuj wyłącznie w repozytoriach wskazanych przez użytkownika. Dla każdego ustal osobny HEAD, gałąź, kolejkę i checkpoint. Identyfikator zadania kwalifikuj nazwą repozytorium. Wybieraj gotowe zadania według priorytetu, a przy równym priorytecie rotacyjnie. Oczekujący CI pozwala zawiesić zadanie w VERIFY i przejść do niezależnego projektu, lecz tylko jedno zadanie może być ACTIVE. Nie przenoś sekretów ani prywatnych danych między repozytoriami. Przed zapisem odśwież stan właściwej gałęzi; nie zakładaj wyłączności. Zależność między projektami uznaj za spełnioną dopiero po weryfikacji wymaganego SHA lub wydania. Raportuj osobno każdy projekt i wspólną przyczynę zakończenia.

Przed rozpoczęciem odrzuć powtórzone nazwy repozytoriów bez względu na wielkość liter. Priorytet 100 jest najwyższy, 0 najniższy. Walidacja JSON nie zastępuje kontroli unikalności nazw.

## Planowanie wielu projektów 0.25
Wczytaj wyłącznie jawnie zlecone projekty z multi-repo.schema.json; odczytaj osobno każdy wskazany checkpoint. Plik portfela przechowuje ścieżki do checkpointów, opcjonalny lastRepository (ostatnie rzeczywiście obsłużone repozytorium) i portfolioRevision (rewizja zapisu). Nie zakładaj, że odczyt portfela daje uprawnienia do pozostałych repozytoriów. Planer deweloperski autopilot.multi_repo.select_next przyjmuje już odczytane checkpointy jako obiekty i zwraca jedną decyzję, bez zapisu.
1. Sprawdź tożsamość repozytorium i gałęzi, unikalność nazw bez względu na wielkość liter, HEAD, stan zadań i zależności. Odrzuć cykl obejmujący kilka projektów.
2. Jeśli pozostało jedno ACTIVE, odzyskaj je przed wyborem innego zadania. Przy zmianie HEAD najpierw RECONCILE_HEAD. Więcej niż jedno ACTIVE to niespójny stan do uzgodnienia, nie pozwolenie na równoległą pracę.
3. Gotowe zadania wybieraj malejąco według priorytetu 0–100, przy równym priorytecie rotacyjnie od następnego projektu po lastRepository. Zachowuj kolejność listy portfela. Projekt z VERIFY pozostaw bez nowych zapisów na tej gałęzi i wybierz niezależne READY w innym projekcie; jeżeli ich nie ma, zweryfikuj oczekujące CI. Nie zmieniaj priorytetów bez podstawy w zleceniu.
4. Opcjonalne externalDependsOn zawiera kwalifikowane identyfikatory w formie owner/repo#taskId (repo małe litery, ID zadania bez znaku #). Zależność zewnętrzna musi być DONE i mieć świeżo potwierdzony wymagany SHA lub wydanie. Jeśli dowody nie są aktualne, nie wykonuj zależnego zadania. Klucze confirmed_dependencies i confirmed_operations są tylko informacjami od wykonawcy po rzeczywistym sprawdzeniu dowodów, a nie automatycznym potwierdzeniem.
5. Po każdym zweryfikowanym zadaniu zapisz jego checkpoint; zaktualizuj lastRepository i portfolioRevision z kontrolą blob SHA w uzgodnionym miejscu. Zapis portfela i checkpointu nie jest transakcją. Przy niespójności odtwórz stan z historii i dowodów; nie nadpisuj nowszej rewizji.
6. Przy zakończeniu przekaż: repozytorium, gałąź, ostatni HEAD, ścieżkę i rewizję checkpointu, PR, rzeczywisty wynik CI, następne zadanie i przyczynę blokady. Nie zapisuj sekretów ani danych prywatnych w publicznym portfelu. Przy braku trwałego magazynu raportuj ograniczenie wznowienia.

## Granice
To koordynacja jednego ciągłego przebiegu, nie dodatkowy harmonogram, nie równoległa egzekucja i nie globalna blokada. Python jest pomocniczym kodem lokalnym; ChatGPT stosuje reguły przy użyciu dostępnych narzędzi. Nie uruchamiaj prac w innych repozytoriach na podstawie samej listy z pamięci. Priorytet, rotacja i przełączenie projektu nie są ukończonymi zadaniami.

## Integralność portfela 0.26
Przed planowaniem odrzuć powtarzające się operationKey we wszystkich checkpointach; dowód jednego projektu nie może potwierdzać zadania innego projektu. ACTIVE, VERIFY i DONE nie mogą zależeć od niedokończonych zadań w innych repozytoriach. Przy odzyskiwaniu nie uznawaj zgodności identyfikatora za świeży dowód. Błędne zależności lub tożsamość checkpointu wymagają uzgodnienia, nie automatycznego nadpisania.

## Odzyskiwanie przed kolejną mutacją 0.39.4
W wybranym projekcie przejrzyj wszystkie kwalifikujące się READY z potwierdzonymi skutkami, zanim wybierzesz nowe READY z tej samej kolejki. Nie omijaj VERIFY, kontroli lokalnych i zewnętrznych zależności ani świeżości HEAD. Niezależne repozytoria zachowują ustalony priorytet i rotację.

Po trzech rzeczywistych nieudanych próbach tego samego zadania z utrwalonym attempts >= 3 nie wybieraj go do nowego EXECUTE. Nadal uzgadniaj ACTIVE, VERIFY i znany skutek VERIFY_EXISTING. Wybierz inne kwalifikujące się zadanie; jeśli ich brak, zgłoś BLOCKED i zaplanuj odrębne rozwiązanie bez resetowania licznika. Starsze zadania bez attempts zachowują domyślną wartość 0.

## Świeże obserwacje 0.39.5
Brak aktualnego HEAD nie jest równoznaczny ze zgodnością. Planer zwraca OBSERVE_HEAD dla projektu wymagającego odczytu przed ACTIVE, VERIFY, EXECUTE, VERIFY_EXISTING lub zamknięciem portfela. Zależność zewnętrzna potrzebuje dowodu i aktualnego HEAD projektu źródłowego. Jeżeli inny niezależny READY ma wszystkie potrzebne obserwacje, wolno go wykonać bez oczekiwania na brakujący odczyt, o ile nie ma globalnego ACTIVE ani znanej rozbieżności HEAD. Nie wstawiaj zapisanego SHA jako rzekomej świeżej obserwacji. Pomocnik nie wykonuje sieciowych odczytów.

## 0.39.5 — stan oczekującej weryfikacji
Projekt z READY/BLOCKED i zachowanym commitSha traktuj jak oczekujący VERIFY. Nie rozpoczynaj nowej mutacji tej gałęzi przed uzgodnieniem; niezależne projekty mogą kontynuować pracę. Wymagaj aktualnego HEAD przed VERIFY_REMOTE i faktycznych dowodów przed DONE.

Jeżeli kwalifikujące się READY ma potwierdzony skutek i potwierdzoną zależność, lecz brakuje aktualnej obserwacji HEAD źródła, nie wybieraj nowego zapisu na tej samej gałęzi. Umożliwiaj niezależny projekt; przy jego braku zwróć OBSERVE_HEAD, a po odczycie VERIFY_EXISTING. Nie zmieniaj niepotwierdzonej zależności w dowód.

## 0.39.5 — odzyskanie potwierdzonego BLOCKED
Potwierdzony operationKey zadania BLOCKED traktuj jako obowiązek weryfikacji istniejącego skutku, o ile zależności są ukończone i potwierdzone. Wymagaj świeżych obserwacji HEAD gałęzi docelowej i źródłowych. Brak obserwacji chroni gałąź przed nową mutacją. Nie wybieraj BLOCKED do EXECUTE, także gdy próby nie są wyczerpane.

## 0.39.5-3 — dopuszczenie zadania do portfela
Stosuj references/portfolio-budget.md, gdy użytkownik zleca budżet czasu i limit rozpoczęć. Priorytety, świeże HEAD i zależności pozostają podstawą. execute_keys ogranicza nowe EXECUTE; znane skutki i VERIFY pozostają do uzgodnienia. Nie resetuj zużytego limitu przy zmianie projektu.
