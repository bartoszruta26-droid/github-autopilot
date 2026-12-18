# Diagnostyka startu bez natywnego odczytu umiejętności

Niezależny moduł diagnostyczny działa lokalnie w Pythonie, bez katalogu
`chatgpt-plugin/skills`, sieci i mechanizmu ładowania umiejętności. Nie jest
automatycznie wywoływany w ChatGPT i nie przyznaje uprawnień.

Przykład klasyfikacji obserwacji z 15 grudnia 2026:

```bash
python -m autopilot.startup_diagnostics --catalog yes --native-read failed \
  --package-version 0.43.3-6.27 --package-read ok --github-read ok
```

Wynik rozróżnia katalog, wersję paczki, natywny odczyt i odczyt GitHub.
`--package-read ok` oznacza rzeczywisty odczyt wymaganych plików paczki,
`failed` oznacza zaobserwowany błąd, a domyślne `unknown` brak wyniku.
Sama wersja z metadanych nie potwierdza odczytu plików; znana wersja pozostaje
ważną obserwacją nawet po błędzie odczytu treści. Żaden z tych stanów nie
potwierdza aktywacji natywnej.
Wersję natywną podawaj wyłącznie po udanym odczycie instrukcji.
Jeżeli odczyt treści powiódł się, ale dokładna wersja natywna nie jest
potwierdzona, użyj `--native-read ok_unversioned` bez `--native-version`.
Wersja paczki nie zastępuje brakującej wersji natywnej; wynik porównania
pozostaje `unknown`. Ten stan nie spełnia bramki NATIVE z BOOTSTRAP.md. Odczyt
metadanych pakietu nie zastępuje natywnego odczytu; rozbieżne wersje pozostają
widoczne. Dane wejściowe muszą pochodzić z rzeczywistej obserwacji. Sam
klasyfikator nie pozyskuje dowodów, a jego wynik nie potwierdza aktywacji,
wykonania zadań, uprawnień do zapisu ani dostępności równoległych wykonawców.

W przypadku nieudanego odczytu stosuj istniejący kontrakt w BOOTSTRAP.md:
FALLBACK wymaga autoryzowanego źródła i pełnego SHA; DIRECT_GITHUB wymaga
niezależnie autoryzowanego kompletnego zakresu. Nie deklaruj NATIVE,
nie rozszerzaj zakresu i nie powtarzaj zapisu o nieznanym skutku.
Nie zmieniaj trybu Chat na Work automatycznie.

Testy lokalne:

```bash
python -m unittest discover -s tests -p test_startup_diagnostics.py -v
```

Naprawa natywnego odczytu wymaga odrębnego testu rzeczywistego hosta ChatGPT.
