# Odbiór AutoPilot w innych rozmowach i repozytoriach

Stan 7 XII 2026. Testy są zależne od [PR #331](https://github.com/bartoszruta26-droid/github-autopilot/pull/331), baza tej gałęzi: `cfe6b185e9369cb2e503a2f3cd635145c4c50b8a`. Prywatne wydanie oraz manifesty na main: 0.43.3-6.11. Dokument nie oznacza wydania, scalenia ani akceptacji po stronie hosta.

| Kontrola | Wynik w tej próbie | Granica |
| --- | --- | --- |
| Dwa syntetyczne repozytoria, dwie logiczne rozmowy, rozpoczęcie i wznowienie | Potwierdzono odrębne klucze i zachowanie właściwego HEAD | Brak żywych sesji Chat/Work |
| Ten sam cel, odrębny logiczny przebieg | Dwa odrębne klucze | Brak operacji GitHub z testów |
| Instrukcje natywne i zastępcze, ten sam cel | Źródło procedury rozróżnione od celu; odczyt przez bezpośrednią integrację w modelu Chat/Work | Decyzja planera nie jest wykonaniem, zawsze `executionVerified=false` |
| Oficjalny odczyt GitHub z osobnego przebiegu | `Hive_monitor@362cf5165d60f732a36a2bdeaf8f798932ea8f43` oraz `book-parserX@c4c42e7ad04d3b2ed9eed30c2ddda0b88dce0133` odczytane | Dowód dostępu tego wykonawcy, nie dostępności w innych rozmowach |

Trzy nowe testy i dziesięć zgodnych testów istniejących przeszły lokalnie na bazie PR #331. Aby odtworzyć samą nową macierz, wykonaj `python3 -m unittest discover -s tests -p test_repository_bridge_positive_matrix.py`. Bez tokenów i zewnętrznych usług.

## Bramka oddzielnego odbioru

W każdym rzeczywistym środowisku testowym zapisz osobno: zaobserwowany host, faktycznie dostępną wersję instrukcji, narzędzie odczytu, przypięty publiczny lub uprawniony cel, źródło procedury, rzeczywisty wynik odczytu i zakres testu. Nowy czat i ponowne wejście do tego samego czatu powinny mieć odrębnie opisane wyniki. Brak testu hosta pozostaje `NOT_RUN`, a nie potwierdzeniem integracji. Nie przechodź do mutacji lub używania danych innego projektu na podstawie tych odczytów. Wydanie wymaga własnego SHA, zgodnych manifestów, wymaganych kontroli i potwierdzenia aktualizacji osobno.
