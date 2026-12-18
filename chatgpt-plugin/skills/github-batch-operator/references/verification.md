# Weryfikacja
Sprawdź diff, regresje, uprawnienia i zgodność z zakresem. Dla kodu uruchom adekwatne testy, jeśli dostępne; dla kursu sprawdź indeks, treść, źródła i składnię diagramów. Powiąż dowody z SHA. Oczekujący CI nie jest sukcesem. W trakcie oczekiwania utrwal VERIFY; tylko jedno zadanie może być ACTIVE. Wróć do weryfikacji po uzyskaniu wyniku CI.

Weryfikuj zapis przez odczyt z dokładnego SHA commitu, a CI przez zgodność head_sha. Nie uznawaj testów starszego commitu za dowód dla nowego. Oddziel potwierdzenie zapisu od zaliczenia testów.

## Dowody przyrostowe
Zachowuj zwięzły rejestr: ścieżka, commit, kryterium, wynik testu. Ponownie weryfikuj tylko dowody dotknięte zmianą; końcowe CI musi dotyczyć aktualnego HEAD.

## Bramki 0.34
Stosuj operation-guard.md: przed zapisem zakres i reguły z aktualnego SHA, po zapisie odczyt treści i diff oraz wymagane CI tego commitu. Nie kończ całego przebiegu po jednym zweryfikowanym zadaniu; zastosuj continuity.md.

## CI 0.35
Stosuj ci-diagnostics.md: zweryfikuj tożsamość workflow, run ID i próbę oraz komplet wymaganych zadań. PASS jednego workflow nie zastępuje wszystkich kryteriów akceptacji. Zachowuj dokładny SHA.

## Przegląd 0.36
Stosuj code-review.md: powiąż ustalenia z bieżącym SHA, udokumentuj pokrycie i rozwiąż wysokie lub krytyczne problemy przed uznaniem odpowiedniej bramki wydawniczej za zaliczoną. Nie wnioskuj o kompletności z pustej listy.

## Wydanie 0.37
Stosuj release-gates.md. Przed scaleniem potwierdź PR, uprawnienia, bieżące SHA, CI i przegląd. Po scaleniu porównaj drzewa, a po publikacji odczytaj pakiet i metadane. Nie używaj wyniku CI innego drzewa jako dowodu.

## CI-WAIT-RESUME-V1
CI-WAIT-RESUME-V1: po zapisie i odczycie commitu utrzymuj zadanie VERIFY, zapisz dokładny SHA/ref, wymagane workflow/jobs, run/attempt, czas ostatniej obserwacji, deadline, licznik prób i nextCheckAt. Oczekujące CI nie stanowi samodzielnego powodu zakończenia. Domyślne pauzy 15/30/60 s, domyślnie do 40 odczytów, okno do 35 min w granicach wspólnego terminu; zachowaj jawny niższy lub zapisany limit, respektuj Retry-After i wspólny budżet 32 min (180 s na nowy commit); nie resetuj deadline. Faktyczna pauza tylko przez zaobserwowany autoryzowany timer wykonawcy. Bez timera wykonaj niezależne READY zadanie na izolowanym ref i ponownie odczytaj CI przy najbliższej uzasadnionej okazji; nie udawaj pauzy ani nie wykonuj sztucznego spinu. Przed i po odczycie sprawdź HEAD/tree oraz kompletną, stabilną obserwację workflow i jobów. CI_PASS -> weryfikacja wszystkich kryteriów -> DONE -> wybór następnego zadania w tej samej sesji bez „kontynuuj”. CI_FAIL -> rzeczywiste logi, diagnoza i do trzech uzasadnionych prób naprawy w autoryzowanym zakresie; nie osłabiaj testów. Przy wyczerpaniu czasu/prób lub braku bezpiecznej operacji zapisz PENDING_CI, dokładny następny krok i nextCheckAt jeśli znany. Wznowienie poza sesją wyłącznie przez istniejący autoryzowany dostępny wykonawca; nie twórz harmonogramu ani nie obiecuj pracy w tle. Wszystkie komunikaty zgodnie z CLOCK-PREFIX-V2. Lokalny autopilot.ci_wait.wait_for_ci współpracuje z autoryzowanym czytnikiem GitHub, transportem gh i lokalnym runnerem. Nie jest transportem MCP ani dowodem działania hosta ChatGPT.

## DEFAULT-PROFILE-V2 / HOST-EXECUTION-CONTRACT-V6
Stosuj aktualny kanoniczny profil github-batch-operator. Pierwszy przebieg naprawczy, drugi i kolejne rozwojowe: 4 wersje × 12 prac × 12 zadań × do 8 merytorycznych commitów. Jeden termin 32 min (jawne ustawienie ma pierwszeństwo), do 180 s na commit, VERBOSE po każdym rzeczywistym commicie z SHA, statusem readback/CI i następnym krokiem. Nie resetuj terminu, nie twórz sztucznych commitów; zachowaj checkpoint i kontynuuj w granicach zakresu i możliwości wykonawcy. Domyślne błędy przejściowe: do trzech prób, przerwy 5/15 s; błąd utrwalenia stanu nie jest błędem dostawcy. Brak rzeczywistego timera oznacza brak potwierdzonej pauzy.


LIVENESS-CONTINUITY-V3: stosuj kanoniczny kontrakt host-execution-contract.md. Lokalna pętla wymaga niezależnego weryfikatora; nieznany efekt, niezweryfikowane CI lub niespełnione kryteria pozostają ACTIVE/VERIFY. Pomiary lokalne nie są pomiarami hosta. Nie kończ na samym odczycie, jeżeli istnieje autoryzowana gotowa jednostka.

<!-- AP-END 0.43.12 66aa240ef466 -->
