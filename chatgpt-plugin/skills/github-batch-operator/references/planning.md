# Planowanie
Ustal zakres, kryteria akceptacji i graf zależności. Wybierz najważniejsze gotowe zadanie. Rozbij duże zadania na samodzielnie weryfikowalne zmiany. Nie licz operacji narzędzi jako zadań. Aktualizuj kolejkę po zmianie HEAD.

## Kolejka wykonawcza
Każde zadanie ma konkretną następną operację, kryterium akceptacji i zależności. Po odczycie wybierz zapis lub test, zamiast ponownie planować. Po udanym zapisie zweryfikuj wynik i natychmiast wybierz następne gotowe zadanie. Gdy CI oczekuje, zapisz stan VERIFY i zakończ bieżącą operację. Nie oznaczaj zadania DONE. Wybierz niezależne zadanie tylko po zawieszeniu poprzedniego, bez równoległych zapisów.

## Efektywność odczytów
Grupuj niezależne odczyty, pobieraj tylko potrzebne zakresy i zachowuj SHA odczytanych plików. Nie powtarzaj pełnego audytu bez zmiany HEAD. Przed zapisem sprawdź aktualność blob SHA.
