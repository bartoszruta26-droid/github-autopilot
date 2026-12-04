# Karta weryfikacji kandydata 0.39.9-9

Stan z 4 grudnia 2026 r. To zapis kontroli kandydata, a nie deklaracja wydania, scalenia lub gotowości do publikacji.

## Zakres źródłowy

- W chwili kontroli `main` wskazywał `fe037318b112a3a43245a3831ce1d1f4d28c912e`.
- Łańcuch roboczy: [#73](https://github.com/bartoszruta26-droid/github-autopilot/pull/73) → [#74](https://github.com/bartoszruta26-droid/github-autopilot/pull/74) → [#75](https://github.com/bartoszruta26-droid/github-autopilot/pull/75). Każdy PR był szkicem. #74 i #75 mają gałęzie poprzedników jako bazy, nie `main`. Kontrolowano pełny zakres 10 commitów i 27 zmienionych plików między ówczesnym `main` a końcem tego łańcucha.
- Dokładny HEAD kontrolowanego kodu: `d263551bb495caedee2249108fbe762803ee9a8e`; drzewo: `ec575697d299405a0aafd327d9d86b0c05a1da41`. Ta karta jest osobnym zapisem, nie częścią testowanego HEAD.
- #73 uzgadnia dowody CI i przenośność generatora. #74 doprecyzowuje obserwowany czas CI, pułap prób i uzgadnianie źródła trybu zastępczego. #75 doprecyzowuje tożsamość lokalnej blokady, ciągłość rezerwacji i powiązanie dowodu z rewizją monitorowanego uruchomienia. Nie oznacza to blokady rozproszonej ani testu wykonawcy Work.
- Nie doliczać osobno zmian z konfliktowego #68; ich uzgodnienie z aktualnym źródłem śledzi #73.

## Wyniki, które można odtworzyć

| Kontrola | Wynik | Granica wnioskowania |
|---|---|---|
| [GitHub Actions 47331873957](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47331873957) | `verify` i `bwe-cpu`: sukces. `verify` zalogował wskazany HEAD i drzewo; główna kolekcja: 1518 testów, 27 pominiętych, bez błędów. | Wyniki nie przechodzą na późniejszy HEAD. Pominiętych scenariuszy nie uznajemy za zaliczone. |
| Odczyt katalogu `chatgpt-plugin/` i kontrolna paczka | 74 pliki, w tym 25 `SKILL.md`. Bajty wszystkich plików zgodne z identyfikatorami blob Git. ZIP odczytany w całości bez błędów; oba manifesty zgodne co do nazwy, wersji i interfejsu. | Sprawdzono artefakt roboczy wyłącznie lokalnie. To nie jest pakiet wydany ani test aktualizacji w Plugin Creator. |
| Wersja prywatna w katalogu użytkownika | Przy kontroli wydanie `0.39.9-8`. | Stan z chwili kontroli; przed aktualizacją odczytać ponownie. |

## Przejście do wydania

1. Uzgodnić zakres docelowy całego łańcucha i gotowość szkiców. Nie scalać samego dolnego PR jako pełnej wersji, jeśli wydanie ma objąć poprawki z wyższych PR.
2. Przed scaleniem odświeżyć dokładny HEAD, bazę, konflikty i wymagane testy. Stan „zielony” nie oznacza jeszcze gotowości wydania.
3. Po scaleniu ustalić wynikowy SHA na `main`, zweryfikować jego zakres i przygotować paczkę z tego źródła. Nie aktualizować prywatnej wtyczki z paczki roboczej. Potwierdzić wersję po aktualizacji niezależnie od wersji widzianej przez bieżącą sesję.
4. Realną ewaluację [AP-025](HOST_EVALUATION.md) raportować osobno. Nie potwierdzono jej dla kandydata; nie oznaczać jako ukończonej na podstawie CI lub odczytu ZIP.
