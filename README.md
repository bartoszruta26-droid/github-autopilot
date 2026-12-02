# GitHub AutoPilot

Orkiestrator bezpiecznej, mierzalnej pracy na repozytoriach GitHub. Rozdziela instrukcje wtyczki ChatGPT od rzeczywistego wykonawcy GitHub Actions.

## Zaimplementowano

- Dokładnie **2 przebiegi × 2 cykle × 2 uruchomienia = 8 etapów** w domyślnej sesji.
- Możliwość skonfigurowania od 1 do 16 etapów.
- Kontrolę czystości drzewa roboczego i SHA przed/po zmianach.
- Osobny commit dla faktycznie zapisanych zmian i kontrolę `git diff --cached --check`.
- Checkpoint po każdej operacji oraz raport `.autopilot-state/report.json`.
- Testy jednostkowe oraz godzinny workflow w GitHub Actions z artefaktami raportów.
- Bezpieczny tryb `--dry-run` bez modyfikowania repozytorium.

## Lokalne uruchomienie

```bash
python -m unittest discover -s tests -v
python -m autopilot.runner --repo bartoszruta26-droid/github-autopilot \
  --task "Sprawdź poprawność przebiegów" --passes 2 --cycles 2 --launches 2 --dry-run
```

## Wykonywanie z AI

Tryb rzeczywisty wymaga `AUTOPILOT_EXECUTOR`: absolutnej ścieżki do **zaufanego programu**, który przyjmuje instrukcję przez standardowe wejście, może edytować katalog roboczy i zwraca JSON, np.:

```json
{"summary": "Dodano kontrolę danych wejściowych", "changed": true, "tests": "python -m unittest: passed"}
```

Program wykonawczy **nie jest jeszcze dostarczony ani uwierzytelniony**; runner nie pozwala udawać jego działania. Nie używa powłoki do interpolowania instrukcji, ale podłączony proces może wykonywać dowolne działania zgodnie ze swoimi uprawnieniami — dlatego powinien działać w izolowanym środowisku, z kontrolą budżetu i minimalnymi uprawnieniami. Runner blokuje modyfikacje `.github/`, nie wykonuje push ani merge.

### Automatyczne wykonania

Workflow `.github/workflows/autopilot.yml` jest zaplanowany na **17. minutę każdej godziny** i może zostać uruchomiony ręcznie. Uruchamia testy oraz osiem bezpiecznych etapów symulacyjnych i przekazuje raport jako artefakt GitHub Actions. Planowane uruchomienie przez GitHub nie gwarantuje wykonania dokładnie o wskazanej minucie.

**Nie wykonuje samodzielnych zmian AI w obcych repozytoriach.** Do tego etapu potrzebny jest odrębny, uwierzytelniony wykonawca AI z ograniczonym dostępem do repozytoriów oraz osobny, sprawdzony przepływ tworzący gałęzie i PR. Nigdy nie wstawiaj kluczy API lub tokenów do repozytorium.
