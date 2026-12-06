# Selekcja i kompresja kontekstu 0.31

1. Ustal repozytorium, pełny SHA, zakres zadania i niezbędne źródła: pliki zmieniane, kontrakty, testy, dowody CI i aktualny checkpoint. Oddziel wymagane od opcjonalnych. Wykorzystaj repo-map.md. Nie uznawaj mapy za treść kodu.
2. Dla każdej ścieżki potwierdź blob SHA, źródłowy commit, rozmiar lub brak danych i priorytet 0–100. Nie wprowadzaj treści poufnych, poza zakresem ani z innego SHA. Filtr nazw nie gwarantuje braku sekretów. Budżet bajtów oznacza wielkość danych źródłowych, nie tokeny ani limit hosta.
3. Zarezerwuj wszystkie wymagane źródła przed opcjonalnymi. Jeżeli wymagane źródło jest niedostępne, przestarzałe, wykluczone lub nie mieści się w budżecie, nie pomijaj go po cichu. Ustal węższy zakres, zweryfikuj rozmiar, podziel zadanie lub oznacz zależną operację BLOCKED. Nie twierdź, że gotowe do zapisu.
4. Opcjonalne źródła dobieraj deterministycznie: malejący priorytet, rosnący rozmiar, ścieżka. Pomijaj te, które nie mieszczą się w pozostałym budżecie. Raportuj powód pominięcia. Nie traktuj nieznanego rozmiaru jako zera. Odczytuj tylko potrzebne pliki z potwierdzonego SHA.
5. Kompresja instruktażowa: sporządź krótkie streszczenie zweryfikowanych faktów, kryteriów akceptacji, decyzji, otwartych problemów i odnośników do pełnych źródeł. Zachowaj dokładne identyfikatory SHA, ścieżki, stan testów i błędy. Oznacz hipotezy i niewiadome; nie zastępuj kodu lub dowodu streszczeniem, gdy wymagany jest oryginał. Nie usuwaj informacji o ryzyku, uprawnieniach ani niespełnionych kryteriach. Nie twierdź, że zmodyfikowano okno kontekstu ChatGPT.
6. Przy zmianie HEAD, zakresu lub dostępu ponownie uzgodnij źródła. Nie zachowuj prywatnych streszczeń poza autoryzowanym miejscem. Po selekcji wykonuj właściwą kolejkę; raportuj rzeczywiste odczyty, wykluczenia i budżet.

Pomocnik autopilot.context.select_context wybiera wyłącznie metadane. Nie kompresuje rzeczywistych tokenów, nie czyta plików i nie uruchamia się automatycznie w ChatGPT. Inspiracja architektoniczna Aider i OpenHands; kod własny.

## Utrzymanie 0.39.5
Ustal wymagane ścieżki niezależnie od listy otrzymanych metadanych. Pomocnik przyjmuje opcjonalne required_paths; brak wymaganej ścieżki oznacza MISSING_REQUIRED i blokuje gotowość. Wymaganie ma pierwszeństwo przed flagą opcjonalności źródła. Jeżeli metadane jawnie wskazują inne repozytorium lub nieregularny plik (symlink, submoduł, drzewo), odrzuć źródło i zablokuj zależne zadanie. Brak opcjonalnych metadanych zachowuje zgodność starszego formatu, lecz nie zastępuje niezależnego sprawdzenia tożsamości i typu źródła przez wykonawcę.

## Integralność przodków ścieżki 0.39.5
Metadane tego samego repozytorium i aktualnego commitu nie mogą wskazywać potomka zwykłego pliku, dowiązania, submodułu ani sprzecznego wpisu przodka. Jeżeli przodek jest obserwowany, musi mieć type=tree i mode=040000. Brak przodka na częściowej liście metadanych nie oznacza kompletności; obce i przestarzałe wpisy nie są dowodem aktualnego drzewa. Nie pobieraj zawartości na podstawie sprzecznych metadanych.


LIVENESS-RECOVERY-V2: stosuj kanoniczny kontrakt host-execution-contract.md. Odroczenie opcjonalnych integracji, kontrolowane odzyskiwanie DIRECT_GITHUB, izolacja awarii i prywatny skrót nie zastępują aktualnych uprawnień, niezależnej weryfikacji ani pełnego checkpointu. W lokalnym runnerze obserwuj faktyczne oczekiwanie; w Chat brak sterowania nie daje niezależnego timera.


CONTEXT-REQUIRED-FIRST-V1: w lokalnym load_context_bundle sprawdź zakres wszystkich wybranych ścieżek przed pierwszym odczytem. Odczytaj źródła wymagane przed opcjonalnymi niezależnie od kolejności przekazanej listy. Gdy brakuje wymaganego źródła, nie wykonuj zbędnych odczytów opcjonalnych ani nie deklaruj ich ponownego użycia; raportuj deferredPaths oddzielnie od missing (nieobecne w paczce, nie dowód zdalnego braku). Zachowaj dokładną tożsamość blobów, liczniki faktycznych wywołań callbacku i bramkę gotowości. Brak gotowości nie uchyla walidacji budżetu. Nie utożsamiaj oszczędności w teście lokalnym z pomiarem hosta ChatGPT.


COMPACT-PROFILE-GATE-V1: prywatny compact_checkpoint zachowuje pełne profilePass, Retry-After i pierwotny budżet. Dla zapisanego profilu wymagany jest świeży observed_at; brak/regres/koniec czasu blokuje wybór, lecz nie usuwa obowiązków ACTIVE/VERIFY. Ogólny plan_resume nie zna kolejności roadmapy, granic okna i limitów commitów; jego EXECUTE, VERIFY_EXISTING, BLOCKED lub COMPLETE dla profilu oznacza wyłącznie RESELECT_PROFILE z pełnym checkpointem i właściwym selektorem. Przy wznowieniu odtwórz widok z aktualnego pełnego źródła, nie traktuj skrótu ani jego zegara jako zgody na zapis. Zwykły historyczny widok bez profilu zachowuje dotychczasową semantykę; każdy rzeczywisty zapis nadal wymaga własnej świeżej bramki czasu.


CONTEXT-CACHE-RECHECK-V1: w load_context_bundle potwierdź przy użyciu każdy wcześniej dopuszczony cache hit. Jeżeli poprzedni callback usunął wpis lub nastąpiło wyparcie LRU, odczytaj ponownie wyłącznie już dopuszczoną niezmienną ścieżkę, o ile nie jest odroczona przez bramkę wymaganego źródła. Nie licz nieistniejącego wpisu jako ponownego użycia. Sprzeczna tożsamość bloba blokuje wynik; nie naprawiaj jej przez cichy nadpis. Zachowuj autoryzację zakresu oraz rzeczywiste liczniki callbacków. Nie jest to dowód unieważnienia uprawnień hosta.
