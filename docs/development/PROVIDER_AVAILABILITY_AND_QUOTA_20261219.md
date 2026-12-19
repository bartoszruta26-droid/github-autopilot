# Dostępność integracji a limit wykonania

Stan: projekt kontraktu raportowania, bez zmian zachowania, na bazie `4a269c0e7a19ed842edcbd731509d03ae0250c6a`. Nie stanowi potwierdzenia, że którekolwiek narzędzie zostało uruchomione przez natywny harmonogram Chat.

## Dwie oddzielne obserwacje

1. **Dostępność przed akcją**: dotychczasowe statusy inicjalizacji, w tym dostępne narzędzie, brak potwierdzenia lub brak połączenia. Wpis katalogu nie jest dowodem możliwości wykonania.
2. **Wynik konkretnej akcji**: zapis o skutku próby. Opcjonalny stan „limit usługi” rozpoznawać tylko z jednoznacznego, bieżącego rezultatu dostawcy. Nie przypisywać limitu po samym ogólnym kodzie błędu ani nie wywodzić z limitu, że narzędzie jest odłączone. Zachować tylko nazwę dostawcy, typ akcji i bezpieczną kategorię rezultatu; pełny komunikat może zawierać dane nieprzeznaczone do raportowania.

## Macierz odbioru na syntetycznych obserwacjach

| Obserwacja | Raport i dalsza decyzja |
|---|---|
| Context7 widoczny, wynik dokumentacji jednoznacznie podaje wyczerpanie limitu | Dostępność pozostaje potwierdzona; odczyt dokumentacji nieudany z powodu limitu. Bez ponawiania tego wywołania, kupowania zasobów ani prób obejścia limitu. |
| Context7 widoczny, odpowiedź ogólnie nieprawidłowa bez potwierdzenia limitu | Nieznana przyczyna wyniku, nie limit i nie odłączenie. Nie liczyć pracy jako wykonanej. |
| Sam wpis Replit w katalogu, stan połączenia nieznany | Nie zgłaszać wykonania ani proponować ponownej instalacji na podstawie samego wpisu. |
| Wyraźny brak połączenia Replit, niezależna dokumentacja z Context7 zakończona limitem | Osobno zapisać oba wyniki; nie zastępować jednego drugim. Żadnego automatycznego łączenia kont. |
| Repozytorium i zakres GitHub niezależnie potwierdzone | Kontynuować tylko kolejne jawnie niezależne, dozwolone zadania niewymagające zablokowanego odczytu. Nie przedstawiać alternatywnej pracy jako wykonania zablokowanego zadania. |

## Zweryfikowany punkt bazowy

W istniejącym jobie verify `50385723558/155450165564` na powyższym SHA potwierdzono 24 różnych nazw zaliczonych testów modułu inicjalizacji. Obecne testy wspierają oddzielenie katalogu od dostępności, izolację awarii opcjonalnej i rozdzielenie gotowości od uprawnienia. Powyższa nowa macierz jest **planem regresji**, nie testem wykonanego kodu. Nie wywoływano dostawców, nie uruchamiano nowego CI i nie instalowano wtyczek.
