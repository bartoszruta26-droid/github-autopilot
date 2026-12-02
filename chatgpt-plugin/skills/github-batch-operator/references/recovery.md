# Odzyskiwanie
Przy konflikcie odczytaj aktualny blob i uzgodnij zmiany. Przy nieznanym wyniku zapisu odczytaj HEAD i plik przed ponowieniem. Przy błędzie przejściowym ponów najwyżej dwa razy, respektując ograniczenia. Po trzech próbach bez postępu zmień strategię. Przy braku uprawnień nie obchodź blokady.
