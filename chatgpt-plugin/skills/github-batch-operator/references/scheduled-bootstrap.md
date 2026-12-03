# Start zaplanowany / delegowany — GitHub-first
Nie istnieje tu API aktywacji prywatnej wtyczki przez tekstową wzmiankę. Sesja harmonogramu, dot, innego chatbota albo ręcznego czatu może mieć odmienny rejestr umiejętności. Wybór aplikacji i jej udostępnienie zależą od hosta.

## Jedna bramka, konkretna następna operacja
1. Rozpoznaj rzeczywiście dostępne narzędzia GitHub i natywną umiejętność github-batch-operator. Pusta lista umiejętności nie oznacza braku GitHub. Jeżeli host udostępnia ponowne rozpoznanie, wykonaj maksymalnie jedną dodatkową próbę przy niezmienionym stanie; nie ponawiaj samych wzmianek. Ponowienia rzeczywistych przejściowych błędów wykonania/zapisu pozostają odrębną procedurą.
2. Przy odczytanej natywnej umiejętności i potwierdzonym dostępie do repozytorium wybierz NATIVE. Przy braku umiejętności oraz zgodzie na źródło zastępcze, **następna operacja GitHub** to odczyt pełnego SHA uzgodnionego ref repozytorium bartoszruta26-droid/github-autopilot. Odczytaj manifest chatgpt-plugin/plugin.json, SKILL.md oraz potrzebne referencje z tego samego SHA zgodnie z bootstrap.md. Po zgodności źródeł wybierz FALLBACK.
3. Po NATIVE lub FALLBACK nie wracaj do rozpoznawania przy niezmienionych warunkach. Następna rzeczywista operacja GitHub: odczyt aktualnego HEAD repozytorium docelowego, właściwego PR lub indeksu, oraz checkpointu, jeśli istnieje. Nie zakończ na odczycie instrukcji ani raporcie inicjalizacji.
4. Jeżeli odczyt źródła zastępczego rzeczywiście zawiódł lub nie ma zgody na to źródło, a polecenie użytkownika zawiera wystarczające niezależne instrukcje i autoryzuje pracę bez AutoPilot, wybierz DIRECT_GITHUB. To zwykła praca przez GitHub, nie natywny AutoPilot i nie zweryfikowany FALLBACK. Zachowaj wszystkie wymagania projektu. Jeśli zakres lub niezbędne uprawnienia są niepotwierdzone, blokuj zależne operacje. Brak Superpowers, Replit, Context7 czy innych opcjonalnych narzędzi nie blokuje niezależnej pracy.
5. Ustal pierwsze nieukończone zadanie z repozytorium docelowego, wykonaj, zapisz spójny wynik, odczytaj i zweryfikuj SHA, sprawdź wymagane testy; przejdź do kolejnego. Przy błędzie zapisu uzgodnij zdalny stan przed ponowieniem. Cel 24 nie usprawiedliwia sztucznych commitów. Zgody platformy, zakres i limity pozostają nadrzędne.

## Obserwowalność
Raport końcowy: mode, observedSkillVersion, sourceSha (tylko FALLBACK), rzeczywisty wynik odczytu repozytorium docelowego i HEAD, próby zapisu, potwierdzone commity, testy, następne zadanie. Gdy nie wykonano próby repozytoryjnej mimo dostępnego narzędzia, raportuj INITIALIZATION_NOT_ADVANCED zamiast awarii GitHub. Sam odczyt instrukcji nie jest zadaniem merytorycznym. Gdy host nie daje możliwości wywołania, nie deklaruj wymuszenia ani automatycznego przełączenia do innej sesji.

## Krótkie polecenie do wklejenia przed właściwym zakresem harmonogramu
@GitHub AutoPilot @GitHub @Superpowers
VERBOSE 3, DEBUG 3.

Wykonaj pracę, nie raport samej inicjalizacji. Sprawdź raz dostępność natywnego github-batch-operator i narzędzi GitHub. Jeżeli rejestr umiejętności jest pusty, a GitHub działa, natychmiast odczytaj pełny SHA main repozytorium bartoszruta26-droid/github-autopilot i z tego SHA chatgpt-plugin/plugin.json oraz chatgpt-plugin/skills/github-batch-operator/SKILL.md z potrzebnymi referencjami. Jeżeli źródło nie jest dostępne, wykonaj bezpośrednio przez GitHub poniższy autoryzowany zakres, zgodnie z jego wymaganiami; oznacz DIRECT_GITHUB. Po odczycie instrukcji następną operacją ma być odczyt HEAD i właściwych plików repozytorium docelowego. Nie kończ na sprawdzaniu wtyczek. Wykonaj kolejne zadania sekwencyjnie, zapisuj i weryfikuj commity, cel 24. Raportuj NATIVE, FALLBACK lub DIRECT_GITHUB, rzeczywiste SHA, testy i blokady. Nie zmieniaj uprawnień, nie obchodź zgód i nie uruchamiaj dodatkowych sesji.

Zachowaj właściwy zakres projektu pod tym poleceniem. Wzmianka @ nie jest dowodem aktywacji. Szablon wymaga świadomej zgody na pracę bez natywnej umiejętności i na zaufane źródło zastępcze. Nie stanowi gwarancji udostępnienia narzędzi ani wykonania przez hosta.

## Pomocnik diagnostyczny
Autopilot.scheduled_start.scheduled_start_plan klasyfikuje niezależnie zaobserwowane fakty i wskazuje READ_FALLBACK_SOURCE, READ_TARGET, EXECUTE_NEXT_TASK lub STOP_DEPENDENT_WORK. Nie wykonuje tych operacji ani nie aktywuje wtyczki. DIRECT_GITHUB wymaga wyraźnej zgody na niezależny zakres oraz kompletnych instrukcji. startup_completion rozróżnia INITIALIZATION_NOT_ADVANCED, NO_VERIFIED_WORK, WORK_VERIFIED i BLOCKED. W sesji bez lokalnego Pythona stosuj reguły tekstowo, nie blokuj się na niedostępności pomocnika.

Domyślnie VERBOSE 3 i DEBUG 3. Raportuj chronologię rzeczywistych operacji z bezpiecznymi dowodami, statusami, próbami i następnym krokiem. Nie zamieniaj diagnostyki w przeszkodę rozpoczęcia pracy.

## Migracja starszych poleceń
Pomocnik `autopilot.schedule_prompt.plan_migration` przygotowuje lokalną propozycję zmiany znanego nagłówka harmonogramu, usuwa rozpoznane ograniczenie DEBUG i dodaje GitHub-first oraz VERBOSE 3 / DEBUG 3. Zachowuje pozostały tekst i odrzuca jawne niższe poziomy, powielone znaczniki oraz nierozpoznane nagłówki. Sprawdza SHA-256 wcześniej odczytanego polecenia; to nie jest blokada atomowa ani wywołanie platformy. Przed osobno autoryzowanym zapisem odczytaj aktualny tekst i porównaj diff, zachowaj zakres, daty i stan aktywności, po zapisie ponownie odczytaj. Prywatne polecenia nie trafiają do publicznego repozytorium. Migracja nie aktywuje natywnej wtyczki i nie nadaje uprawnień DIRECT_GITHUB.
