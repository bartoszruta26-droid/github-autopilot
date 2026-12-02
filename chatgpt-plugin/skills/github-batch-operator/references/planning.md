# Planowanie
Ustal zakres, kryteria akceptacji i graf zależności. Wybierz najważniejsze gotowe zadanie. Rozbij duże zadania na samodzielnie weryfikowalne zmiany. Nie licz operacji narzędzi jako zadań. Aktualizuj kolejkę po zmianie HEAD.

## Kolejka wykonawcza
Każde zadanie ma konkretną następną operację, kryterium akceptacji i zależności. Po odczycie wybierz zapis lub test, zamiast ponownie planować. Po udanym zapisie zweryfikuj wynik i natychmiast wybierz następne gotowe zadanie. Gdy CI oczekuje, wykonaj niezależną pracę bez zmiany testowanego zakresu.

## Efektywność odczytów
Grupuj niezależne odczyty, pobieraj tylko potrzebne zakresy i zachowuj SHA odczytanych plików. Nie powtarzaj pełnego audytu bez zmiany HEAD. Przed zapisem sprawdź aktualność blob SHA.
