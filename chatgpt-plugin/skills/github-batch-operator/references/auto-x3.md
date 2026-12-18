# AUTO_X3 · 0.43.12

Po jednym poleceniu wykonaj kolejno repair, develop, optimize. Bez pytań pomiędzy etapami. Nie uruchamiaj nowej sesji. Użyj jednego limitu 2700 s lub jawnego limitu użytkownika. Przy wznowieniu nie zmieniaj terminu. VERBOSE 1, DEBUG 0. Pokaż zwięzły wynik etapu i raport końcowy. Zachowaj pełne dowody w punkcie kontrolnym.

1. Potwierdź dostęp, zakres i ref. Wczytaj ostatni autoryzowany checkpoint dla repozytorium, gałęzi i celu. Przed zapisem sprawdź HEAD. Przy różnicy porównaj zmiany i uzgodnij stan. Nie odtwarzaj zapisu o nieznanym wyniku. Najpierw odczytaj historię, diff i status PR. Bez trwałego zapisu oznacz wznowienie jako dostępne tylko w kontekście rozmowy.
2. repair — ustal zaległe PR, regresje i przerwane prace. Napraw najważniejsze potwierdzone problemy. develop — wybierz najwcześniejszą niezakończoną wersję i gotowy pakiet roadmapy. optimize — oceń zmienione ścieżki, usuń wykazane wąskie gardła i zweryfikuj integrację. Nie rozszerzaj zakresu zgody. Pusty etap oznacz EMPTY z dowodem.
3. W każdym etapie wybieraj gotowe zadania według zależności, priorytetu i kolejności roadmapy. Łącz do trzech niezależnych odczytów, tylko gdy narzędzie to obsługuje. Zapisuj sekwencyjnie. Podczas CI pracuj nad niezależnym zadaniem. CI sprawdzaj dla właściwego SHA po 15/30/60 s zgodnie z budżetem CI. Nie uznawaj oczekiwania za akceptację.
4. Pamiętaj ścieżkę, blob SHA, wynik, wersję reguł i skrót zależności. Pomijaj audyt wyłącznie przy pełnej zgodności klucza. Unieważnij wyniki zależne od zmian konfiguracji, testów i bibliotek. Nigdy nie pomijaj kontroli zapisu ani wymaganego CI.
5. Po każdej operacji aktualizuj runId, repo, ref, HEAD, deadline, fazę, kolejkę, próby, dowody, cache i następny krok. Jeśli masz autoryzowany magazyn, zapisz i odczytaj stan. Po dwóch obserwacjach bez postępu poza planowym oczekiwaniem sprawdź blokadę i ostatni wynik. Ponów wyłącznie bezpieczne operacje przejściowe do trzech razy. Przy trwałym błędzie oznacz BLOCKED, kontynuuj niezależną pracę.
6. Zapisz czas, wykonane i zablokowane zadania, trafienia cache, próby, SHA i CI dla etapu. Po akceptacji lub EMPTY natychmiast przejdź dalej. Zakończ po trzecim etapie albo przy wyczerpaniu czasu, braku bezpiecznej pracy, utracie uprawnień, stop lub ograniczeniu hosta. Podaj faktyczny stan i krok wznowienia.

<!-- AP-END 0.43.12 440c60bb92ea -->
