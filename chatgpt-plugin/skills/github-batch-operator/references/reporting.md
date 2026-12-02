# Raport
Podaj zakres, liczbę ukończonych jednostek, rzeczywiste SHA, PR, wyniki testów, blokady, następne zadanie i przyczynę zakończenia. Rozróżnij COMPLETE, BATCH_END, BLOCKED, HOST_LIMIT, USER_STOP, UNKNOWN. Nie zgaduj limitu. Raport cząstkowy nie kończy pracy.

## Bramka końcowa
Przed odpowiedzią końcową sprawdź stan kolejki, ostatni wynik narzędzia i możliwość wykonania następnej operacji. Sam odczyt, odkrycie narzędzi ani raport nie stanowią ukończonej jednostki implementacyjnej. Jeżeli pozostała bezpieczna operacja w uzgodnionym zakresie, wykonaj ją przed raportem. Przy zakończeniu niepełnym podaj ostatni zweryfikowany wynik, konkretną przyczynę i następną operację. Nie przypisuj zakończenia limitowi bez dowodu.

## Kontrola przedwczesnego zakończenia
Przed raportem końcowym rozróżnij brak gotowych zadań od niewykonania dostępnej operacji. Jeżeli kolejka zawiera READY i narzędzie jest dostępne, wykonaj następną operację. Nie traktuj liczby wywołań, samego odczytu ani raportu jako postępu. UNKNOWN oznacza nieustaloną przyczynę, nie potwierdzony limit.

## Raportowanie podczas pracy
Po potwierdzonej operacji podaj krótki komunikat z właściwą ikoną: 🧠 Superpowers — analiza; 📚 Context7 — dokumentacja; 🤖 AutoPilot — kolejka; 🐙 GitHub — zapis i SHA; 📦 Plugin Creator — pakiet lub publikacja; 🧪 testy; 🔄 ponowienie; 🔙 naprawa regresji; 📈 wzrost celu; 📉 spadek celu; 🔀 scalenie. Nie przypisuj narzędziu operacji, której nie wykonało. Raportuj cel początkowy, zweryfikowane zadania, przyczynę adaptacji i następny cel. Raport nie zastępuje pracy.
