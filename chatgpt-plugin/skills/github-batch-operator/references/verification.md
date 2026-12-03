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
