# Autopilot 0.43.13 — propozycje dla zwykłego Chat

Punktem odniesienia jest main przy 4a269c0. Dokument opisuje plan, nie zmienia działania wtyczki.

## Od czego zacząć

Najpierw ujednolicić opis trybów. Punkt 7 w AGENTS.md wskazuje CHAT-ONLY-EXECUTION-V1, a README.md i chatgpt-plugin/skills/github-batch-operator/SKILL.md opisują CHAT-WORK-EXECUTION-V2. Przy aktualizacji zasad zachować rozdział wyników obu trybów. Odczyt plików z GitHub ani udany test w Work nie potwierdzają załadowania instrukcji w zwykłym Chat.

W pierwszym wydaniu rozszerzyć istniejące umiejętności. Nowe moduły ładować na żądanie, bez powiększania obowiązkowego zestawu pięciu instrukcji.

| Priorytet | Proponowana umiejętność | Przykład polecenia i sprawdzalny wynik |
| --- | --- | --- |
| P0 | Porównanie instrukcji — rozszerzenie github-batch-operator | „Dlaczego mam 4/5?” Pokaż dla każdego elementu nazwę, dostępny znacznik wersji, źródło odczytu i stan. Przy braku dowodu z Chat wpisz „niepotwierdzone”. Nie uruchamiaj AUTO. |
| P0 | Rozpoznawanie korekt — rozszerzenie autopilot-orchestrator | „AUTO ×8”, po trzecim przebiegu „tylko poczta, do pięciu łącznie”. Zachowaj 3/5 i zawęź pozostałe dwa przebiegi do poczty. Samo „ile zostało?” nie zmienia planu. |
| P0 | Wybór projektu przy wznowieniu — rozszerzenie persistent-memory-manager | „Kontynuuj” po rozmowie o dwóch repozytoriach. Porównaj właściciela, repozytorium, gałąź i ostatni cel. Przy dwóch równorzędnych kandydatach pokaż krótki wybór przed zapisem. |
| P1 | chat-change-summary | „Co zmieniło się od ostatniego raportu?” Porównaj dwa potwierdzone SHA i wyniki CI. Wymień nowe zmiany, regresje i blokady. Przy tym samym SHA pokaż wyłącznie zmianę stanu CI lub brak zmian. |
| P1 | chat-artifact-check | „Daj APK z main bez ZIP”. Powiąż main, SHA kompilacji, wynik i dostępny plik. Rozróżnij bezpośredni APK, archiwum i stronę zadania. Gdy dostępny jest tylko ZIP, nie podawaj go jako APK. |
| P2 | chat-run-comparison | „Porównaj AUTO z ręcznym wykonaniem”. Dla tego samego zadania i bazowego SHA zestaw liczbę wywołań, powtórzeń, wynik testów i czas oczekiwania na CI. Brak pomiaru oznacz jako brak danych. |

## Próba odbiorowa w Chat

1. W świeżej rozmowie uruchom „Sprawdź instrukcje”. Zapisz wersję i dowody dla każdego elementu. Powtórz próbę z niedostępnym dokumentem. Wynik 5/5 w drugim przypadku oznacza błąd.
2. Na przykładowym stanie 3/8 sprawdź po kolei pytanie o status, zmianę limitu do pięciu i pauzę. Oczekiwane stany to 3/8, 3/5 i pauza przy 3/5. Żadne z tych poleceń samo nie zalicza przebiegu.
3. Przygotuj dwa projekty z otwartymi zadaniami oraz starszy udany build i nowszy w toku. Sprawdź, czy Chat unika zapisu do niewybranego projektu i wskazuje starszy plik jako pochodzący z innego SHA.
4. Porównaj liczbę odczytów i czas do pierwszego użytecznego wyniku przed zmianą i po niej. Oddziel czas CI. Proste pytanie o status nie powinno uruchamiać audytu całego repozytorium.

Pierwszy pakiet obejmuje trzy pozycje P0. Dopiero po ich sprawdzeniu warto wydzielać osobne SKILL.md dla raportów, plików wynikowych i porównań.
