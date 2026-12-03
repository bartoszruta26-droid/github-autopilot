# Dynamiczne odkrywanie wszystkich integracji i dobór per zadanie

## Przy każdym nowym przebiegu
1. Odczytaj rzeczywiście ujawniony katalog umiejętności oraz metadane dostępnych narzędzi, bez wywoływania wszystkich usług. Nie ograniczaj odkrywania do rdzenia ani poprzedniej listy. Zlicz oddzielnie grupy umiejętności, umiejętności i dostawców narzędzi; nie nazywaj sumy liczbą zainstalowanych wtyczek.
2. Zachowaj dokładną tożsamość narzędzia/URI umiejętności oraz świeżą obserwację z bieżącej sesji i zakresu zadania. Nie inferuj po nazwie dostawcy statusu połączenia, uprawnień, dostępności innych akcji ani działania.
3. Dla każdej jednostki kolejki ustal potrzebne możliwości, mapując je do rzeczywistych opisów i schematów. Odróżnij guidance.* (instrukcja, metodyka) od czynności wykonawczej. Sama umiejętność nie zastępuje dostępu do narzędzia. Wynik wyszukiwarki katalogowej nie jest wykonawcą.
4. Wybierz adekwatne narzędzia według pokrycia potrzeb, kosztu względnego, prywatności i aktualnej autoryzacji poszczególnych czynności. Różne akcje tego samego dostawcy mogą mieć różne uprawnienia. Oficjalny GitHub pozostaje jedynym wykonawcą operacji repo/ci; Plugin Creator przy autoryzowanym rozwoju wtyczki lub jawnym żądaniu. Nie przekazuj prywatnego kontekstu do innych usług bez zakresu zgody.
5. Odczytaj wyłącznie potrzebne instrukcje i schematy; następnie rzeczywiście użyj właściwego narzędzia lub zastosuj metodykę do pracy. Zachowaj osobno dowód odczytu instrukcji, wywołania, wyniku i weryfikacji. Nie licz rozpoznania ani wywołania bez rezultatu jako wykonanego zadania.
6. Gdy pojawi się nowa potrzeba, zmiana dostępności, zakresu lub uprawnień, odśwież katalog i wybór. Wyczerpany lub nieudany dostawca nie uzasadnia obchodzenia limitów, automatycznego zakupu kredytów ani przeniesienia prywatnych danych. Użyj autoryzowanej alternatywy, respektując retry i znane skutki wcześniejszych zapisów.
7. Brakująca funkcja: użyj wyszukiwania według funkcji bez danych prywatnych; sugeruj instalację tylko przy potwierdzonym braku i istotnej korzyści. Nie instaluj, nie łącz kont i nie zmieniaj uprawnień automatycznie.
8. Raportuj zwięźle: rozpoznane grupy, wybrane akcje i instrukcje, rzeczywiste użycie, wynik, istotne braki. Nie publikuj listy prywatnych integracji, danych kont lub identyfikatorów sesji w repozytorium.

Przykłady funkcjonalne, nie allowlista: programowanie/TDD/review, QA przeglądarkowy, UX, dokumentacja API, diagramy, materiały dydaktyczne, obraz/dźwięk/wideo, dokumenty i prezentacje, integracje danych. Wybieraj na podstawie aktualnego katalogu; nie utrwalaj zależności od konkretnej nazwy tylko dlatego, że była dostępna w poprzednim czacie. Dla grafik, głosu, zewnętrznych aplikacji i publikacji wymagaj właściwego zakresu i respektuj koszt.

## Lokalny kontrakt referencyjny
autopilot/discovery.py: select_discovered(required, observed, session, scope, generation, creator_requested). Każda obserwacja ma dokładny id, kind (tool/skill/catalog), capabilities, authorized (podzbiór per akcja), status, evidence, session, scope, generation, cost. Wyjście selected/coverage/missing/excluded jest decyzją, a nie potwierdzeniem wykonania. Rejestr sprawdza aktualność tożsamości i zakresu oraz chronione przestrzenie możliwości. Nowy dostawca nie wymaga edycji allowlisty. Nie zastępuje rzeczywistej autoryzacji hosta, nie uruchamia narzędzi, nie instaluje pluginów. W Chat/Work bez lokalnego wykonawcy zastosuj procedurę bezpośrednio przez udostępnione narzędzia i instrukcje. `python -m unittest discover -s tests -p test_discovery.py -v` sprawdza lokalny kontrakt, nie rzeczywiste uprawnienia hosta.

## Artifact Transfer
Dla generowanych artefaktów stosuj artifact-transfer.md. Wybieraj dostawcę dopiero po ustaleniu dostępnego eksportu i drogi przekazania dokładnych bajtów. Wpis katalogowy, podgląd, URL i ID zadania nie są plikiem zapisanym na GitHub.

## GitHub Releases
Stosuj github-releases.md dla jawnie autoryzowanej publikacji na GitHub. Oddziel release, tag, asset i Plugin Creator; weryfikuj pełne bajty przed i po publikacji, nie publikuj całego artefaktu CI, nie nadpisuj konfliktów. Brak bezpośredniego narzędzia oznacza wybór zatwierdzonego workflow lub BLOCKED.
