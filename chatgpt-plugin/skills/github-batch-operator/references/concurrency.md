# CONCURRENCY-0.39.4 — równoległe rozmowy i harmonogramy

## 1. Izolacja przebiegów
Każdy niezależny przebieg ma własny niejawny identyfikator logiczny sessionId, kolejkę, licznik prób, timeBudget, checkpointRevision, raport i zakres. Nie zakładaj dostępu do ID rozmowy ChatGPT ani do stanu innych czatów. Użyj rzeczywiście dostępnego stabilnego identyfikatora logicznego lub nowego nieprzewidywalnego tokenu; utrwal go wyłącznie w uzgodnionym prywatnym stanie. Nie używaj nazwiska, tytułu rozmowy, jej treści ani identyfikatora konta w nazwach gałęzi lub publicznych plikach. Wznowienie tej samej kolejki wymaga zweryfikowanej tożsamości repozytorium, gałęzi, sessionId i rewizji, a nie odgadnięcia stanu z innego czatu. Starszy checkpoint bez sessionId nie jest automatycznie przypisywany nowemu przebiegowi: zachowaj istniejący stan, uzgodnij jego właściciela i w razie potrzeby utwórz osobny snapshot po autoryzacji.

Pomocniki session_state_key(repository, branch, session_id) i session_branch(repository, base_branch, session_id) wyznaczają odrębne przestrzenie nazw. SHA-256 nie jest szyfrowaniem; stosuj losowy niejawny identyfikator. Klucz stanu normalizuje wielkość liter repozytorium, zachowuje wielkość liter gałęzi. Do publicznego GitHub zapisuj jedynie uzgodnione, niesensytywne dowody i kod. Przy nowej rozmowie nie wznawiaj automatycznie cudzej kolejki tylko dlatego, że pracuje w tym samym repozytorium.

## 2. Koordynacja według zasobu
| Zasób | Reguła |
|---|---|
| Różne repozytoria | Niezależne kolejki i zapisy, z kontrolą wspólnych limitów dostawcy. |
| To samo repozytorium, różne gałęzie | Oddzielne gałęzie zadaniowe i PR, jeśli zakres autoryzuje ich utworzenie. Uzgodnij wspólne zależności i bazę przed scaleniem. |
| Ta sama gałąź lub ten sam PR | Odczyt aktualnego HEAD przed każdą mutacją, warunkowa aktualizacja oczekiwanego SHA, bez force; nie nadpisuj zmian innego przebiegu. |
| To samo zadanie biznesowe | Stabilny operationKey związany z docelowym zasobem i celem, a nie wyłącznie z sessionId; wyszukaj istniejący skutek i PR przed ponowieniem. Osobne gałęzie nie eliminują zduplikowanej pracy. |
| Wspólny checkpoint | Prywatna tożsamość sesji, rewizja oraz warunek aktualnego blob SHA; w razie zmiany nie nadpisuj snapshotu. |
| Publikacja tej samej wtyczki | Jedna autoryzowana aktualizacja z expected_release_id i niezależnym odczytem wydania; nie ponawiaj po nieznanym wyniku. |
| CI | Dowody przypisane do repozytorium, SHA, workflow, run ID i próby; nie anuluj cudzych przebiegów ani nie uznawaj cudzego CI za własny zapis. |

## 3. Protokół zapisu
1. Odczytaj rzeczywisty zakres, świeży HEAD, właściwe bloby oraz dowody istniejącego skutku operationKey. Sprawdź dostępne narzędzie i uprawnienia.
2. Jeśli operacja już zaszła, VERIFY_EXISTING. Jeśli efekt nieznany, RECONCILE_EFFECT. Jeśli HEAD się zmienił, RECONCILE_HEAD: porównaj rzeczywisty diff z planem, zachowaj zmiany innych wykonawców i przelicz zakres.
3. Dla zapisu na współdzielonej gałęzi wymagaj rzeczywiście dostępnego warunkowego update_ref(expected_sha=odczytany_HEAD, force=false) lub równoważnego mechanizmu warunkowego. Sam odczyt przed zapisem nie jest CAS. Utwórz commit jako potomka odczytanego HEAD; przesuwaj ref tylko warunkowo. Jeżeli narzędzie nie ma takiej ochrony, ISOLATE_OR_BLOCK: wybierz odrębną autoryzowaną gałąź z jednym wykonawcą albo nie wykonuj współdzielonego zapisu.
4. Po konflikcie odczytaj aktualny HEAD, historię i pliki. Nie używaj force, nie usuwaj cudzej gałęzi, nie resetuj licznika prób, nie powtarzaj ślepo. Przy nierozstrzygniętym konflikcie wybierz niezależne zadanie; inaczej raportuj blokadę z dowodem. CAS nie uprawnia do zmiany cudzego zakresu.
5. Odczytaj rzeczywisty commit i jego pochodzenie, zweryfikuj diff i CI. Jeśli kolejny wykonawca przesunął HEAD, nie wymagaj, aby twój commit pozostał najnowszy: potwierdź jego istnienie i obecność w aktualnej historii oraz uzgodnij, czy kryteria nadal są spełnione. W razie wątpliwości zachowaj VERIFY.

Nie deklaruj centralnej blokady, dzierżawy, automatycznego wykrycia innych rozmów ani exactly-once bez rzeczywiście dostępnego koordynatora. CAS pojedynczego ref nie jest atomową blokadą wielu repozytoriów, PR, zadań i publikacji. Procedura jest kooperacyjna: inni klienci muszą respektować te same zasady.

## 4. Lokalny wykonawca
autopilot.concurrency.exclusive_file_lock wykorzystuje nieblokujący flock na trwałym pliku bocznym. save_checkpoint_file obejmuje blokadą zarówno odczyt rewizji, jak i atomową podmianę. Plik boczny musi być regularny, należeć do efektywnego użytkownika procesu, mieć dokładnie jedno dowiązanie i nie udostępniać praw grupie ani innym użytkownikom. Odrzuć niespełniający tych warunków plik bez jego automatycznego usuwania, chmod lub nadpisania; administrator powinien uzgodnić jego pochodzenie. Nie usuwaj pliku blokady przy zwolnieniu, ponieważ inny proces mógł już otworzyć ten sam inode. Po zakończeniu procesu system zwalnia blokadę. ResourceBusy oznacza konkurencyjny lokalny zapis; nie zapisuj do zajętego zasobu. Na hoście bez bezpiecznego flock odmów zapisu zamiast symulować blokadę. To mechanizm dla współpracujących procesów POSIX na lokalnym systemie plików, nie dla niezależnych hostów ChatGPT.

Runner chroni osobno katalog Git worktree i katalog raportu. Opcjonalne AUTOPILOT_SESSION_ID wydziela folder stanu według repozytorium, aktualnego ref i identyfikatora; bez tej zmiennej starsza ścieżka pozostaje wspólna i blokowana podczas działania. Nie uruchamia się automatycznie przez skill. Przy odrębnych worktree i odrębnych katalogach stanu nie ma wspólnej blokady lokalnej; zdalne operacje nadal wymagają ochrony warunkowej.

## 0.39.5 — przestrzeń blokad i odzyskiwanie
Nazwy zasobów kończące się .lock są zastrzeżone dla plików bocznych. Nie używaj ich jako checkpointów ani zasobów lokalnej blokady. Identyfikator repozytorium nie może zawierać segmentu . lub ... Po zakończeniu procesu lokalna blokada jest zwalniana; przed ponownym zapisem odczytaj zachowany snapshot i sprawdź rewizję. Mechanizm wymaga zaufanego katalogu stanu oraz współpracujących procesów, nie chroni przed dowolną podmianą katalogu nadrzędnego przez przeciwnika.

Po uzyskaniu flock ponownie porównaj inode i urządzenie otwartego deskryptora z lstat ścieżki bocznej oraz sprawdź właściciela, liczbę dowiązań i prawa. Wykryta podmiana lub zmiana metadanych blokuje wejście do sekcji krytycznej; nie naprawiaj automatycznie pliku. Jest to dodatkowa kontrola w zaufanym katalogu, nie ochrona przed podmianą po ostatnim odczycie ani blokada rozproszona.
