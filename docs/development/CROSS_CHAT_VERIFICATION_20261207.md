# Lokalna kontrola macierzy między rozmowami

Baza testu: dokładny SHA szkicu [#335](https://github.com/bartoszruta26-droid/github-autopilot/pull/335), `6c22e718eb618d3defa4559eaec3bfc88e8df8cd`. Próba rozszerza wcześniejszą macierz z gałęzi roboczej. Jest testem modelu lokalnego, nie akceptacją hosta.

| Przypadek syntetyczny | Wynik |
| --- | --- |
| Dwa projekty, odrębne sesje; rozpoczęcie i wznowienie | Osobne klucze i HEAD, bez twierdzenia o wykonaniu |
| To samo repo i gałąź, nowe ID logiczne | Odrębny klucz |
| Procedura natywna i zastępcza | Zachowany cel odczytu, źródło procedury rozróżnione |
| Ustalenie dokładnej nazwy przy nazwach podobnych | Wybrany cel, dostęp nadal wymaga niezależnego potwierdzenia |
| Prawidłowy zakres, ale inny zaobserwowany HEAD | RECONCILE_HEAD, ten sam klucz logiczny, checkpoint wejściowy niezmieniony |

Pięć testów macierzy i trzy wybrane istniejące testy akceptujące prawidłowe dane: **8/8 lokalnie** na wskazanym SHA. Nie uruchomiono operacji GitHub z kodu testu, żadnej zewnętrznej usługi ani testu rzeczywistej odrębnej rozmowy Chat/Work. Testy nie potwierdzają pominiętych PR #336–339. Aktualizacja prywatnej wtyczki i scalenie: niewykonane. Status przy zapisie: manifesty na main i prywatna wersja 0.43.3-6.11. Nie używać wyniku jako upoważnienia do zapisu w obcym projekcie.
