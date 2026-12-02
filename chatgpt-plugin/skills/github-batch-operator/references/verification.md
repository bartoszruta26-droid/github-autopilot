# Weryfikacja
Sprawdź diff, regresje, uprawnienia i zgodność z zakresem. Dla kodu uruchom adekwatne testy, jeśli dostępne; dla kursu sprawdź indeks, treść, źródła i składnię diagramów. Powiąż dowody z SHA. Oczekujący CI nie jest sukcesem. W trakcie oczekiwania utrwal VERIFY; tylko jedno zadanie może być ACTIVE. Wróć do weryfikacji po uzyskaniu wyniku CI.

Weryfikuj zapis przez odczyt z dokładnego SHA commitu, a CI przez zgodność head_sha. Nie uznawaj testów starszego commitu za dowód dla nowego. Oddziel potwierdzenie zapisu od zaliczenia testów.

## Dowody przyrostowe
Zachowuj zwięzły rejestr: ścieżka, commit, kryterium, wynik testu. Ponownie weryfikuj tylko dowody dotknięte zmianą; końcowe CI musi dotyczyć aktualnego HEAD.
