# CODE-REPAIR-DISPATCH-V1 — od wpisu audytowego do poprawki

Nie stosuj procedury pisania nowego rozdziału jako zamiennika naprawy istniejącego kodu. Wybierz tę ścieżkę, gdy użytkownik zleca naprawę błędów, regresji, implementacji lub testów. Kanoniczny github-batch-operator nadal jest jedynym właścicielem kolejki, stanu ACTIVE, terminu, zgód i dowodów. Nie twórz drugiej kolejki.

## Pierwsza operacja po odczycie audytu i PR

1. 🤖 Wybierz pierwszy gotowy, autoryzowany identyfikator z istniejącej kolejki. Odczytaj aktualny HEAD wyznaczonej gałęzi roboczej, właściwy PR oraz checkpoint, jeśli dostępny. Nie utożsamiaj main z gałęzią integracyjną. Zmiana HEAD wymaga uzgodnienia; nie nadpisuj nowszych napraw.
2. Ustal rzeczywiste ścieżki źródłowe i symbol na podstawie audytu, mapy repozytorium i aktualnego drzewa. Jeżeli ścieżka nie jest znana, wykonaj ukierunkowany odczyt drzewa lub wyszukanie symbolu. Nie pobieraj ponownie całego audytu, gdy można już odczytać konkretny plik.
3. Odczytaj konkretną funkcję, deklarację i niezbędne miejsca wywołań z pełnego SHA gałęzi docelowej. Odczyt HEAD, metadanych PR, raportu lub historii nie jest odczytem kodu.
4. Potwierdź lub odrzuć usterkę na bieżącym źródle. Gdy poprawka już istnieje, zweryfikuj jej rzeczywisty zakres, readback i wymagane CI, zamiast powtarzać zmianę. Nie licz historycznego commitu jako nowej naprawy.
5. Odczytaj adekwatny test i kontrakt. Jeżeli test nie istnieje, po rzeczywistym sprawdzeniu przygotuj minimalny test regresji lub uzasadniony plan weryfikacji zgodny z regułami projektu. Nie deklaruj odtworzenia usterki ani testów bez wykonania.
6. Przy autoryzowanej naprawie opracuj małą, spójną poprawkę i test. Zachowaj istniejące progi bezpieczeństwa, kontrakty publiczne i wymagane sprawdzenia; zmiany wykraczające poza zakres wymagają właściwej zgody. Nie uzależniaj edycji od dostępności opcjonalnego wykonawcy lokalnego, jeśli można bezpiecznie przygotować kod, a autoryzowane CI może wykonać test.
7. Zweryfikuj diff i świeży HEAD, zapisz na uzgodnionej gałęzi, sprawdź nowy SHA, odczyt plików i wynik wymaganego CI. Oczekujący test oznacza VERIFY, nie DONE. Przy nieznanym skutku zapisu uzgodnij stan przed ponowieniem. Jeżeli oczekujące CI rzeczywiście blokuje zmianę, wybierz niezależny autoryzowany zasób lub odpowiednio izolowaną gałąź bez zmiany testowanego kandydata.

## Pomocnik i dowody

`autopilot.code_repair.plan_code_repair` jest lokalnym klasyfikatorem następnej czynności wybranego zadania. Przyjmuje rzeczywiście zaobserwowany HEAD, autoryzację, inwentarz ścieżek, potwierdzenia odczytu pliku związane z repozytorium, pełnym commit SHA, ścieżką i blob SHA, status ustalenia oraz dowód planu testu. Nie odczytuje GitHub i nie potwierdza samodzielnie autentyczności dowodu. Nie nadaje uprawnień, nie uruchamia testów i nie steruje hostem.

Wyniki LOCATE_SOURCE, READ_TARGET_SOURCE, ASSESS_FINDING, READ_REGRESSION_TEST, LOCATE_OR_DESIGN_REGRESSION, PLAN_REGRESSION, PREPARE_PATCH i VERIFY_EXISTING_FIX to konkretne czynności. Stosuj następnie EXECUTION-GATE-V5 i V5.1 do kontroli, zapisu, uzgodnienia i warunków zakończenia. Nie zamieniaj wyniku klasyfikatora na raport końcowy. Przy braku Pythona zastosuj tę samą procedurę tekstowo. Wynik BLOCKED_SCOPE lub BLOCKED_WRITE_AUTHORIZATION dotyczy zależnej czynności; nie obchodź zgody i nie przechodź do mutacji.

## Samowystarczalne polecenie dla napraw kodu w DIRECT_GITHUB

Po udanym odczycie audytu, HEAD i PR wybierz konkretne niezakończone zadanie z uzgodnionej kolejki. Pierwszą następną operacją ma być odczyt jego pliku źródłowego na aktualnym SHA gałęzi roboczej (albo ukierunkowane ustalenie ścieżki, jeśli jej brak). Sprawdź aktualność usterki, odczytaj test, przygotuj minimalną poprawkę i regresję, sprawdź diff, wykonaj autoryzowany zapis oraz odczytaj SHA i CI. Jeśli naprawa już istnieje, zweryfikuj ją zamiast dublować. Brak lokalnej kompilacji nie blokuje przygotowania bezpiecznej zmiany, jeżeli właściwe CI jest dostępne i wymagane bramki zostaną zachowane. Oczekujące testy pozostają VERIFY. Nie kończ na samym audycie ani po pierwszej zmianie, jeśli istnieje następna autoryzowana operacja. Nie zmieniaj zakresu, harmonogramu, progów bezpieczeństwa ani zgód. Nie obiecuj nowej sesji, nie wymyślaj blokady i nie deklaruj nieprzeprowadzonych testów.


## Zakres ścieżek (0.39.9-7)

Przed odczytem i przygotowaniem poprawki potwierdź dokładny zakres ścieżek odczytu i zapisu. Pomocnik przyjmuje allowed_read_paths, allowed_write_paths i planned_changed_paths; jawna pusta lista niczego nie autoryzuje, a prefiks katalogu musi kończyć się na granicy segmentu. Zależność tylko do odczytu nie musi być zapisywalna. W trybie zgodności starszy wywołujący może pominąć zakresy, ale rzeczywisty wykonawca ma obowiązek ustalić je przed operacją; pomocnik nie rozszerza uprawnień. PLAN_CHANGED_PATHS wymaga konkretnej listy zmian. Przed zapisem ponownie zastosuj operation_guard.preflight z rzeczywistym diffem, świeżym HEAD i regułami projektu. Nie utożsamiaj planu z autoryzacją lub wykonanym zapisem.

## Potwierdzony commit a zakończona naprawa
Użyj committed_repair_decision lub równoważnej procedury tekstowej. Nieuzgodniony zapis pozostaje ACTIVE, potwierdzony zapis bez pełnego wymaganego CI pozostaje VERIFY, a dopiero poprawny odczyt, diff w zakresie i wynik wymaganych testów dla dokładnego SHA pozwalają na DONE. Nie zwiększaj licznika w stanie VERIFY. Przy WAIT_VERIFY wybierz wyłącznie rzeczywiście niezależną pracę bez zmiany testowanego kandydata, zgodnie z kanonicznym checkpointem. Nie licz ponownie tego samego identyfikatora; nie utożsamiaj klasyfikatora z wykonaniem hosta.

## Wymagane workflow a licznik napraw
Gdy projekt wymaga CI, stosuj committed_repair_with_ci (lub równoważne sprawdzenie tekstowe): ustal wszystkie obowiązkowe workflow i joby z reguł projektu, potwierdź dokładny SHA, identyfikator workflow, run ID i próbę oraz kompletność listy jobów. Jeden zielony job, niepełna lista albo wynik z wcześniejszej próby nie wystarcza do DONE. Brak dowodów = VERIFY. Starszy committed_repair_decision przyjmuje już zagregowany, niezależnie zweryfikowany status, nie zastępuje kontroli workflow. Nadal sprawdź odczyt commitu, treść, zakres i unikalny identyfikator zadania przed zwiększeniem licznika.

## Jawny pusty zakres i niezakończona inicjalizacja
Jawne allowed_read_paths=[] blokuje również LOCATE_SOURCE, nawet jeżeli nie ustalono jeszcze żadnej ścieżki źródłowej ani testowej. Nie uruchamiaj wyszukiwania bez autoryzowanego zakresu. PENDING podczas bootstrap oznacza INITIALIZATION_NOT_ADVANCED również przy wcześniejszym odczycie celu: taki odczyt nie potwierdza aktualnej dostępności ani gotowości do wykonania. Nie raportuj tego jako ukończonej inicjalizacji.
