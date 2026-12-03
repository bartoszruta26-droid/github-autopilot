# Bramki operacji 0.34

Przed zapisem: sprawdź konkretną autoryzację, tożsamość repozytorium i gałęzi, tryb ACT/EDIT, plan związany z aktualnym pełnym HEAD, aktualne reguły projektu oraz wszystkie ścieżki zmiany. Sprawdź symlinki, submoduły, poufność i ograniczenia uprawnień. Dopuszczone ścieżki są dokładnymi ścieżkami lub poddrzewami; src nie obejmuje src2. Zakres musi wynikać z polecenia użytkownika. Nie używaj wartości logicznej z niezweryfikowanego checkpointu jako autoryzacji.

Po zapisie: odczytaj faktyczny commit z niezmiennego SHA, porównaj zawartość i diff z celem, sprawdź wymagane testy oraz CI przypisane do tego samego commitu. Przy niezgodności lub oczekiwaniu utrwal VERIFY albo BLOCKED z dowodem. Nie oznaczaj DONE przed spełnieniem wszystkich kryteriów; nie ponawiaj zapisu bez uzgodnienia zdalnego stanu. Jeżeli testy nie są wymagane, jawnie uzasadnij to w planie; znana regresja nie jest sukcesem. Scalanie i publikację kontroluj oddzielnie.

Pomocniki autopilot.operation_guard.preflight i verify_write są lokalnymi klasyfikatorami przekazanych obserwacji. Nie sprawdzają samodzielnie dostępu, nie blokują narzędzi hosta, nie wykonują testów i nie potwierdzają prawdziwości dowodów. W ChatGPT wykonuj rzeczywiste odczyty i kontrole; nie deklaruj automatycznej bramki platformy.

## Współbieżność
Stosuj concurrency.md: świeży HEAD, stabilny operationKey, warunkowy expected_sha i force=false dla współdzielonej gałęzi. Przy nieznanym skutku lub zmianie HEAD najpierw uzgodnij stan. Brak warunkowej mutacji oznacza izolację w autoryzowanej gałęzi albo blokadę.

## Dosłowna tożsamość gałęzi 0.39.5
W checkpointach, przestrzeni sesji, bramce zapisu i pamięci projektu stosuj jedną walidację dosłownej nazwy gałęzi Git. Nie rozwijaj skrótów checkout ani wyrażeń reflog, nie interpretuj składni rewizji, zakresów i refspeców jako nazwy gałęzi. Zachowuj wielkość liter i poprawne nazwy hierarchiczne; rzeczywisty ref i uprawnienia sprawdzaj osobno. Walidator semantyczny nie zastępuje odczytu GitHub.

## 0.39.5 — integralność opcjonalnych obserwacji CI
Brak wymaganych testów może dopuścić niezależny odczyt commitu i diff bez CI, jeżeli plan uzasadnia taki zakres. Jeżeli jednak podano SHA albo wynik CI, wymagaj kompletnej pary dotyczącej dokładnie tego commitu i sukcesu. Nie ignoruj obcych, częściowych, oczekujących ani negatywnych obserwacji poprzez ustawienie tests_required=False. Brak dowodu pozostawia weryfikację otwartą.
