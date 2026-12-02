# Odzyskiwanie
Przy konflikcie odczytaj aktualny blob i uzgodnij zmiany. Przy nieznanym wyniku zapisu odczytaj HEAD i plik przed ponowieniem. Przy błędzie przejściowym ponów najwyżej dwa razy, respektując ograniczenia. Po trzech próbach bez postępu zmień strategię. Przy braku uprawnień nie obchodź blokady.

Jeżeli nie ma gotowego zadania, sprawdź zależności i wybierz niezależne zadanie z uzgodnionego zakresu. Nie powtarzaj odkrywania narzędzi, jeśli ich schematy są już dostępne. Nie przypisuj braku postępu limitom bez potwierdzenia.
