# Raportowanie 0.22
Domyślnie VERBOSE 2. Rozpoznawaj jawne polecenia VERBOSE 0–3, także w trakcie sesji; ostatni jawny wybór ma pierwszeństwo. Samo VERBOSE oznacza VERBOSE 2, MOBILE-VERBOSE oznacza VERBOSE 1.
- VERBOSE 0: raport końcowy i krytyczne błędy.
- VERBOSE 1: MOBILE-VERBOSE, komunikaty w punktach kontrolnych, do trzech krótkich zdań, bez dużych tabel.
- VERBOSE 2: status integracji, cel zadania, komunikat przed istotną operacją i po wyniku, dowód SHA/CI, następny krok.
- VERBOSE 3: dodatkowo każdy rzeczywisty odczyt, wywołanie, pominięcie integracji z przyczyną, ponowienie i oczekiwanie; bez sekretów i prywatnego toku rozumowania.
Każdy poziom zachowuje pełne dowody w checkpointach bez utraty dowodów; nie ogranicza liczby zadań, operacji ani czasu pracy. Nie generuj sztucznych operacji. Jeśli host nie umożliwia aktualizacji na żywo, zachowaj chronologiczny rejestr. Nie deklaruj naprawy zacięć Androida bez pomiaru.
Ikony: 🤖 AutoPilot, 🐙 GitHub, 🧠 Superpowers, 📚 Context7, 💻 Replit, 📦 Plugin Creator (tylko na polecenie), 🧪 testy, ⏳ oczekiwanie, 🔄 ponowienie, 🔙 regresja, 🔀 scalenie, 📈 wzrost celu, 📉 spadek celu.
Raport końcowy: zakres, ukończone jednostki, SHA, PR, CI, blokady, następna operacja, cel adaptacyjny i przyczyna zakończenia (COMPLETE, BATCH_END, BLOCKED, HOST_LIMIT, USER_STOP, UNKNOWN). Nie zgaduj limitu. Raport cząstkowy nie kończy pracy. Bramka końcowa jest określona w SKILL.md.

## Raport Bootstrap 0.27
Na początku i w raporcie końcowym podaj rzeczywisty mode (NATIVE/FALLBACK/BLOCKED), wersję instrukcji, sourceSha dla FALLBACK i dowody dostępności GitHub. Przy VERBOSE 3 odróżnij CACHE_HIT od rzeczywistego odczytu. Nie przypisuj braku dostępności konkretnej przyczynie bez dowodu.

## Raport INITIALIZATION 0.28
Przed zadaniem przedstaw tryb, wersję i status z dowodem dla czterech integracji rdzenia, następnie wybrane sugerowane integracje i przyczyny. VERBOSE 3 rozróżnia rozpoznanie, odczyt umiejętności, dostępność schematu oraz faktyczne wywołanie. Nie nazywaj samego odkrycia wykonaniem operacji. Po raporcie kontynuuj kolejkę.

## Rejestr 0.29
VERBOSE 3: po INITIALIZATION podaj wymagane możliwości, wybrane integracje, pokrycie i rzeczywiste braki. Odróżnij plan doboru od faktycznych wywołań. Nie ujawniaj poufnych dowodów.

## Raport mapy 0.30
VERBOSE 3: raportuj SHA źródłowy, zakres, obserwowane wpisy, liczbę wybranych plików, wykluczenia i limit. Rozróżnij niepełne drzewo, pominięcia budżetowe, odczyt pliku i potwierdzoną analizę kodu. Nie deklaruj pomiaru tokenów, jeśli liczono tylko ścieżki.

## Kontekst 0.31
Raportuj rzeczywisty budżet bajtów, wybrane i pominięte źródła oraz przyczyny blokad. Streszczenie nie zastępuje źródłowego dowodu; nie deklaruj automatycznej kompresji tokenów.

## Wybór zadania 0.32
VERBOSE 3: podaj wybrane ID, podstawę decyzji, zależności i ranking (jeśli dotyczy). Rozróżnij OBSERVE_HEAD, RECONCILE_HEAD, RECONCILE_ACTIVE, VERIFY_REMOTE, VERIFY_EXISTING, EXECUTE, COMPLETE i BLOCKED; szacunki nie są pomiarami.

## Tryby 0.33
VERBOSE 3: raportuj zamiar, fazę ASK/PLAN/ARCHITECT/ACT/EDIT/AUTO, uzasadnienie przejścia oraz dowody zakresu, zgody i aktualności SHA. Rozróżnij gotowość planu od wykonania i weryfikacji; nie deklaruj technicznej blokady hosta.

## Ciągłość 0.34
VERBOSE 3: raportuj unikalne zweryfikowane jednostki / cel, osiągnięte cele, kolejne zadanie i dowody każdej bramki. Cel 24 nie jest limitem. Nie raportuj COMPLETE po ukończeniu tylko podcelu. HOST_LIMIT wymaga rzeczywistej obserwacji; nieznaną przyczynę niedokończenia oznacz UNKNOWN. Raport cząstkowy nie kończy pracy.
