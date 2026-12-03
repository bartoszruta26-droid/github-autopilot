# Planowanie
Ustal zakres, kryteria akceptacji i graf zależności. Wybierz najważniejsze gotowe zadanie. Rozbij duże zadania na samodzielnie weryfikowalne zmiany. Nie licz operacji narzędzi jako zadań. Aktualizuj kolejkę po zmianie HEAD.

## Kolejka wykonawcza
Każde zadanie ma konkretną następną operację, kryterium akceptacji i zależności. Po odczycie wybierz zapis lub test, zamiast ponownie planować. Po udanym zapisie zweryfikuj wynik i natychmiast wybierz następne gotowe zadanie. Gdy CI oczekuje, zapisz stan VERIFY i zakończ bieżącą operację. Nie oznaczaj zadania DONE. Wybierz niezależne zadanie tylko po zawieszeniu poprzedniego, bez równoległych zapisów.

## Efektywność odczytów
Grupuj niezależne odczyty, pobieraj tylko potrzebne zakresy i zachowuj SHA odczytanych plików. Nie powtarzaj pełnego audytu bez zmiany HEAD. Przed zapisem sprawdź aktualność blob SHA.

## Mapa i zakres 0.30
Przy nieznanej strukturze lub zmianach wieloplikowych zastosuj repo-map.md. Najpierw metadane drzewa z jednego pełnego SHA, następnie tylko potrzebne odczyty. Ustal zależności z rzeczywistego kodu, nie z nazw plików. Przy prostym zadaniu ogranicz odczyty do wskazanych ścieżek.

## Selekcja kontekstu 0.31
Po mapie zastosuj context-selection.md: zarezerwuj wymagane źródła, dobierz opcjonalne w budżecie, blokuj zależne operacje przy brakujących dowodach. Zachowaj pochodzenie streszczeń.

## Ranking 0.32
Przy wyborze następnego zadania zastosuj next-task.md. Odzyskanie i dowody mają pierwszeństwo przed rankingiem gotowych zadań. Priorytet, odblokowania, wpływ i nakład nie zastępują autoryzacji.

## Tryby 0.33
Zastosuj execution-modes.md. Jawny tryb tylko do odczytu nie zapisuje checkpointu. W AUTO przygotuj plan i wymagany projekt, a następnie wykonuj autoryzowane zadania w jednym przebiegu. Przed mutacją potwierdź HEAD planu, zakres i zgodę.

## Ciągłość 0.34
Stosuj continuity.md: cel 24 nie jest limitem, wybierz następny autoryzowany cel po ukończeniu bieżącego. Ustal konkretne kryteria, unikaj sztucznego dzielenia zadań. Przed zapisem zastosuj project-rules.md i operation-guard.md.

## Przegląd 0.36
Po code-review.md przenieś potwierdzone usterki do kolejki z kryteriami akceptacji. Nie wykonuj automatycznie odłożonych sugestii ani zmian poza zakresem; po zmianie HEAD uzgodnij dowody.

## Wydanie 0.37
W kolejce rozróżnij przygotowanie, scalenie, pakiet, publikację i odczyt kontrolny według release-gates.md. Wymagaj odrębnej autoryzacji działań zewnętrznych. Blokada jednej bramki nie kończy niezależnej pracy.

## Chat/Work i pamięć 0.38
Stosuj host-routing.md, project-memory.md i work-handoff.md. Wykonuj gotowe zadania bez powtórnej zgody w uzgodnionym zakresie. Przekazuj wyłącznie konieczną operację Work; zweryfikuj powrót i kontynuuj kolejkę.
