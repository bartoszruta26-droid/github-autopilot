# Ponowne rozpoznanie integracji 0.35

1. Po pierwszym komunikacie @GitHub @Superpowers @Replit @Context7 rzeczywiście sprawdź udostępnione narzędzia i adekwatne umiejętności. Dla każdej pozycji zachowaj bieżącą obserwację i stan z initialization.md. Dodatkowe integracje uwzględnij tylko wtedy, gdy ich możliwości są niezbędne do zadania. Plugin Creator wymaga jawnego polecenia.
2. Dla brakujących UNKNOWN, INSTALLED lub UNAVAILABLE wypisz jeden komunikat z nazwami poprzedzonymi @, w kolejności rdzenia, następnie wymaganych dodatkowych integracji. Jeżeli brakuje np. Context7, wypisz @Context7. Nie powtarzaj dostępnych pozycji. Wykonaj rzeczywiste ponowne rozpoznanie dostępnych schematów i umiejętności, ewentualnie katalogu, jeśli jest dostępny. Nie wysyłaj do katalogu prywatnych danych. Sama wzmianka nie jest żądaniem aktywacji wykonywanym przez hosta.
3. Zapisz próbę ponowienia dopiero po dokonaniu obserwacji. Jedna dodatkowa próba na integrację w tej samej sesji i zakresie potrzeb; nie powtarzaj bez zmiany warunków. Świeże AVAILABLE po ponowieniu pozwala rozważyć właściwe użycie, nie nadaje zgody na operacje. Przy potwierdzonym NOT_INSTALLED zaproponuj instalację, a przy NOT_CONNECTED połączenie przez użytkownika, jeśli integracja jest potrzebna. Nie instaluj, nie łącz ani nie zmieniaj uprawnień bez zgody.
4. Gdy ponowienie nie pomaga, oznacz nierozwiązaną zależność i jej dowód; blokuj tylko operacje rzeczywiście od niej zależne. Przy braku GitHub nie wykonuj zapisów repozytorium. Kontynuuj inne gotowe cele. Nie używaj tekstowych wzmianek do uruchamiania kolejnego czatu, automatyzacji czy obchodzenia ograniczeń.
5. W VERBOSE 3 rozróżnij początkową obserwację, wypisaną komendę, faktyczną próbę rozpoznania i jej wynik. Nie licz rozpoznawania jako zrealizowanego zadania merytorycznego. Zachowuj tylko istotne informacje w checkpointcie.

Pomocnik autopilot.initialization.retry_plan planuje ponowienie na podstawie świeżych obserwacji i wcześniej wykonanych prób; nie wywołuje wtyczek. Wymaga rzeczywistej kontroli hosta przez wykonawcę. Nie ma gwarancji udostępnienia nowych narzędzi w istniejącej rozmowie.

## 0.39.5 — aliasy integracji
Normalizuj jawnie znane aliasy BrowserAct/Browser Act/browser-act/browser_act oraz PluginCreator/Plugin Creator. Nie obchodź bramki Plugin Creator przez alternatywną pisownię. Próba ponowienia dotyczy jednej znormalizowanej integracji, nie każdej jej nazwy. Nie utożsamiaj aliasu z potwierdzeniem tożsamości dostawcy.

## Gdy narzędzie jest widoczne, ale nie daje potrzebnego wyniku

| Zaobserwowany wynik | Dalszy krok w tym samym czacie | Czego nie deklarować |
| --- | --- | --- |
| Context7 działa, ale nie znalazł biblioteki lub zwrócił dokumentację innej wersji | Jeśli dostępna, odczytaj oficjalną dokumentację właściwej wersji i zapisz źródło. Gdy wersji nie potwierdzono, odłóż tylko czynności zależne od tej informacji. | Braku instalacji, zgodności wersji ani weryfikacji przez Context7. |
| Replit nie jest dostępny dla autoryzowanego projektu | Jeśli test nie zależy od środowiska Replit, uruchom go w dozwolonym izolowanym środowisku na danych syntetycznych. Nazwij faktyczne środowisko i ograniczenia. | Testu w Replit, walidacji wdrożenia ani potwierdzenia działania usługi. |
| Host zgłosił limit wykonania | Zapisz ograniczenie i odłóż pracę, której dotyczy. Nie przełączaj na Work ani inną sesję w celu obejścia limitu. | Nowego przebiegu, wykonania testu ani zużycia kredytów bez danych rozliczeniowych. |

Przykład wpisu: „Context7 udostępniony, brak dokumentacji wymaganej wersji. Odczytano oficjalną dokumentację wersji X; test lokalny, nie Replit”. Samo rozpoznanie narzędzia nie jest zweryfikowanym zadaniem.
