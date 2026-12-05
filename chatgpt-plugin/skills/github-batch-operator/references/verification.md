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
CI-WAIT-RESUME-V1: po zapisie i odczycie commitu utrzymuj zadanie VERIFY, zapisz dokładny SHA/ref, wymagane workflow/jobs, run/attempt, czas ostatniej obserwacji, deadline, licznik prób i nextCheckAt. Oczekujące CI nie stanowi samodzielnego powodu zakończenia. Domyślne pauzy 15/30/60 s, do 12 odczytów, respektuj Retry-After i wspólny budżet 32 min (180 s na nowy commit); nie resetuj deadline. Faktyczna pauza tylko przez zaobserwowany autoryzowany timer wykonawcy. Bez timera wykonaj niezależne READY zadanie na izolowanym ref i ponownie odczytaj CI przy najbliższej uzasadnionej okazji; nie udawaj pauzy ani nie wykonuj sztucznego spinu. Przed i po odczycie sprawdź HEAD/tree oraz kompletną, stabilną obserwację workflow i jobów. CI_PASS -> weryfikacja wszystkich kryteriów -> DONE -> wybór następnego zadania w tej samej sesji bez „kontynuuj”. CI_FAIL -> rzeczywiste logi, diagnoza i do trzech uzasadnionych prób naprawy w autoryzowanym zakresie; nie osłabiaj testów. Przy wyczerpaniu czasu/prób lub braku bezpiecznej operacji zapisz PENDING_CI, dokładny następny krok i nextCheckAt jeśli znany. Wznowienie poza sesją wyłącznie przez istniejący autoryzowany dostępny wykonawca; nie twórz harmonogramu ani nie obiecuj pracy w tle. Wszystkie komunikaty zgodnie z CLOCK-PREFIX-V2. Lokalny autopilot.ci_wait.wait_for_ci jest synchronicznym modułem z wstrzykniętymi callbackami; nie jest nowym transportem MCP, integracją runnera ani dowodem działania hosta.
