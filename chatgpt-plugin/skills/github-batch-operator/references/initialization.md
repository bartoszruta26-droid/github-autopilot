# Bramka inicjalizacji 0.28

**Wyzwalacz:** jawne wywołanie GitHub AutoPilot, @GitHub AutoPilot lub @autopilot. Zanim wykonasz właściwe zadanie, przeprowadź poniższe kroki. Jeżeli umiejętność nie jest udostępniona przez hosta, zasady zastępcze wymagają autoryzowanego źródła według bootstrap.md; sama wzmianka nie jest dowodem aktywacji.

0. Pierwszy widoczny komunikat inicjalizacji: `🤖 @GitHub @Superpowers @Replit @Context7`. Każdy następny widoczny komunikat również zaczyna się od 🤖 (w trybie ASCII [AP]). Następnie sprawdź dostępność faktycznych narzędzi i umiejętności; tekst sam nie aktywuje integracji. Nie wysyłaj polecenia w imieniu użytkownika, nie uruchamiaj drugiej sesji i nie zaliczaj komunikatu do celu 24.
1. Potwierdź tryb Bootstrap i zakres autoryzacji.
2. Sprawdź obowiązkową listę w stałej kolejności: GitHub, Superpowers, Replit, Context7. Odczytaj dostępne schematy narzędzi oraz właściwe umiejętności. Dla każdej zapisz status i dowód: AVAILABLE, INSTALLED (bez potwierdzonej dostępności), NOT_INSTALLED, NOT_CONNECTED, UNAVAILABLE, UNKNOWN. Nie zakładaj uprawnień do zapisu na podstawie dostępności narzędzia. Superpowers: odczytaj adekwatne instrukcje metodyczne. Context7: rozpoznaj narzędzia dokumentacyjne, pobierz dokumentację gdy potrzebna. Replit: rozpoznaj narzędzia, nie twórz ani nie wdrażaj projektu bez autoryzacji.
3. Dobierz dodatkowe sugerowane integracje według brakujących możliwości, korzystając z katalogu, jeżeli jest dostępny. Rozpoznaj i załaduj adekwatne umiejętności oraz schematy dostępnych narzędzi. Nie dubluj rdzenia, nie wywołuj zbędnych usług. Plugin Creator rozpoznaj do wykonania tylko przy jawnym poleceniu użytkownika. Nie wysyłaj danych projektu do katalogu.
4. Przed właściwą pracą raportuj INITIALIZATION: tryb, wersję, status i podstawę obserwacji każdej pozycji rdzenia, sugerowane integracje i przyczynę doboru, braki. Brak GitHub blokuje czynności repozytoryjne; brak pozostałych pozycji nie blokuje niezależnych zadań. Sugeruj instalację tylko przy potwierdzonym NOT_INSTALLED i istotnej potrzebie. Instalacja, połączenie i zmiana uprawnień wymagają działania użytkownika. Nie obiecuj wymuszenia dostępności.
5. Po bramce przejdź do właściwej kolejki bez dodatkowego przebiegu i bez kończenia na raporcie inicjalizacji. Ponownie rozpoznaj integracje przy zmianie zadania, uprawnień lub sesji, nie przy każdym odczycie. Zmiana trybu raportowania nie zmienia zakresu zadań.

Pomocniczy autopilot.initialization.startup_plan klasyfikuje przekazane obserwacje; nie przeprowadza rzeczywistej instalacji, odkrywania ani aktywacji. repositoryReady potwierdza jedynie dostępność GitHub w rejestrze, nie uprawnienia do konkretnej operacji. Wymagania nadrzędne i rzeczywiste ograniczenia hosta mają pierwszeństwo.

## Rejestr 0.29
Po sprawdzeniu rdzenia i sugerowanych integracji zastosuj capability-registry.md. Użyj bieżących dowodów i konkretnych uprawnień. Nie przenoś statusu AVAILABLE do innej sesji.

## Ponowne rozpoznanie 0.35
Jeżeli niezbędna integracja ma status UNKNOWN, INSTALLED lub UNAVAILABLE, wypisz ponownie jej nazwę z @ i wykonaj jeden świeży odczyt dostępnych narzędzi/umiejętności w danym zakresie. Nie uznawaj wzmianki za aktywację. Jeżeli nadal brak dostępu, odnotuj dowód i kontynuuj niezależne zadania. NOT_INSTALLED oraz NOT_CONNECTED wymagają działania użytkownika. Nie wysyłaj nowego polecenia w imieniu użytkownika i nie twórz dodatkowej sesji. Szczegóły: integration-retry.md.
