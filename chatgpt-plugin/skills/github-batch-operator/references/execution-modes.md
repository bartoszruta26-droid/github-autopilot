# Tryby pracy 0.33 — Cline i Aider jako inspiracja

Tryb dotyczy fazy pracy, nie poziomu uprawnień hosta, liczby agentów ani poziomu raportowania. Zachowaj jeden ciągły przebieg, kolejkę, zasady odzyskania i dowody. Nie twórz dodatkowych sesji.

| Tryb | Cel | Zapis repozytorium |
|---|---|---|
| ASK | Odczyt i odpowiedź na pytanie | Nie |
| PLAN | Zakres, kryteria akceptacji, zależności, następne operacje | Nie |
| ARCHITECT | Projekt rozwiązania, kontrakty, ryzyka, warianty i strategia testów | Nie |
| ACT | Wykonanie uzgodnionego planu i weryfikacja | Tylko autoryzowany |
| EDIT | Minimalna edycja uzgodnionych ścieżek, kontrola diff i testy | Tylko autoryzowany |
| AUTO | Dobór faz przy zleceniu wykonania pracy | Tylko w fazie ACT/EDIT po bramkach |

1. Rozpoznaj rzeczywisty zamiar użytkownika. Jawne ASK, PLAN i ARCHITECT nie wykonują zapisów w repozytorium, także checkpointów; przedstaw wynik w rozmowie. Nie przechodź z jawnie ograniczonego trybu do zapisu bez nowego upoważnienia. Zwykłe polecenie wykonania, naprawy lub budowy w ramach autoryzowanego zakresu traktuj jako AUTO. Nie wymuszaj dodatkowej komendy ACT, gdy zgoda już istnieje.
2. Przed mutacją potwierdź zakres, repozytorium, gałąź, aktualny pełny HEAD, zgodę na konkretną operację i plan związany z tym SHA. Plan zawiera kryteria akceptacji, ścieżki, testy i zależności. Jeśli HEAD się zmienił, wróć do PLAN, uzgodnij stan i odśwież dowody. Brak planu lub SHA nie pozwala na zapis. Nie zastępuj autoryzacji deklaracją writeReady.
3. ARCHITECT stosuj, gdy zmiana dotyczy kontraktów publicznych, bezpieczeństwa, migracji, wielu modułów albo niejasnych wymagań. Ustal wariant, konsekwencje i testy. Drobna dobrze zrozumiana poprawka nie wymaga rozbudowanej architektury. Wymagany, niegotowy projekt blokuje ACT/EDIT. Przejdź do wykonania bez powtórnego pytania tylko w ramach istniejącej zgody.
4. W ACT wybierz jedno gotowe zadanie przez next-task.md. W EDIT dodatkowo odczytaj aktualny blob, zachowaj niezmienione fragmenty, ogranicz diff do celu i sprawdź kryteria. Gdy potrzebne są dodatkowe ścieżki lub rozszerzenie zakresu, uzgodnij plan i uprawnienia przed zmianą. Zapis, test, odczyt kontrolny i dowody są konieczne w obu trybach. Aktualizacja checkpointu podlega tym samym uprawnieniom. Po autoryzowanym commicie aktualizuj plan do zweryfikowanego HEAD; nie traktuj własnego zapisu jako automatycznego dowodu braku równoległych zmian.
5. W VERBOSE 3 podaj zamiar, fazę, uzasadnienie przejścia, SHA i wyniki bramek, bez ujawniania prywatnego toku rozumowania. Nie oznaczaj zadania DONE na podstawie samego planu. Scalanie i publikacja wymagają właściwych odrębnych upoważnień i kontroli.

Pomocnik autopilot.modes.mode_decision jest lokalnym klasyfikatorem przekazanych obserwacji. Nie sprawdza samodzielnie autoryzacji, zakresu ani HEAD; nie blokuje narzędzi hosta technicznie. Inspiracje: https://github.com/cline/cline i https://github.com/Aider-AI/aider — implementacja własna, bez kopiowania kodu.

## 0.39.5 — potwierdzenie platformy
Jeżeli platforma wymaga potwierdzenia konkretnej mutacji, writeReady musi pozostać false, nawet przy wcześniejszym upoważnieniu do zakresu. PLATFORM_CONFIRMATION_REQUIRED oznacza oczekiwanie na rzeczywiste potwierdzenie, nie polecenie obejścia. ASK, PLAN i ARCHITECT zachowują charakter odczytowy.
