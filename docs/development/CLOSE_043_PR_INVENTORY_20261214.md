# 43-C01 / AP-140 — punkt kontrolny inwentaryzacji PR

Data obserwacji: 2026-12-14. Main: `36edce4ab1e908b424c3c74db60493e2e379697e`. Kandydat #434: `df4cc400bd341a070735fb76530996a74d0ea6c2`.

W pierwszej obserwacji pełna strona 1 (100 pozycji) zawierała 15 otwartych PR. Porównano każdy z tych 15 dokładnych head SHA z kandydatem #434 przez API compare. Dla 11 headów merge-base był równy ich SHA i behind_by=0. Kandydat sam ze sobą jest identical. Dla #413, #414, #433 porównanie wykazało diverged; nie wolno uznać ich za scalone. Stan IN_CANDIDATE nie znaczy IN_MAIN ani DONE.

| PR | Head SHA | Stan względem #434 |
|---|---|---|
| #413 | `908e75a98b0c4cabcc34d7905b8aef7ff5e3f527` | SEPARATE_REVIEW |
| #414 | `4449e0c719fb21d4e9acc79929595f89521c4a99` | SEPARATE_REVIEW |
| #419 | `70d4a5fbe8cccda4d62deff4df72d4456432c01b` | IN_CANDIDATE |
| #420 | `10bc4b5ddd5d68889ef6cfe0cda6606273ab0d59` | IN_CANDIDATE |
| #421 | `b25d184ee8e0fba66f2b14b81249979dde3e465e` | IN_CANDIDATE |
| #422 | `73ad3db5a5361c41b6124dc16d0537481fc94172` | IN_CANDIDATE |
| #423 | `29753222a42c459178e3c5cf926b3525b4e63b98` | IN_CANDIDATE |
| #426 | `a4163ab318dc6b5b999d7d329d644d3f9fef2a22` | IN_CANDIDATE |
| #427 | `3a6155943196f3d7a86b977597c9654af297cbf1` | IN_CANDIDATE |
| #428 | `b4e9618a528efc7044e1d4e373d9b5120e87382d` | IN_CANDIDATE |
| #429 | `ed77d54fee316228da12946da7ecc60609770a15` | IN_CANDIDATE |
| #430 | `51ba04f118b962cfe4b004b4d36a01654b8130c0` | IN_CANDIDATE |
| #432 | `b8198fe4ba85f2d013ba0c23bcc973b9a5e7bfe7` | IN_CANDIDATE |
| #433 | `c84a8d1b40ede6469a2ca363020706ae1bc09301` | SEPARATE_REVIEW |
| #434 | `df4cc400bd341a070735fb76530996a74d0ea6c2` | CANDIDATE |

## Kolejny odczyt przed zapisem

Odczyt wykazał 17 otwartych PR; 15 poprzednich head/base pozostało identycznych. Nowe pozycje, jeszcze niezaklasyfikowane: #436 (`26c016f27dd3ba43759f7cf873852e80792ca6a9`), #435 (`4506e51b063a9f37ca7024a45d2509df07d9db3a`).

## Dowody CI i dalsza decyzja

- #433: CI 49382659954, zgodność 49382659997 — success.
- #434: CI 49383063854, zgodność 49383063745 — success.
- #413: CI 49274761908, zgodność 49274761764 — success.
- #414: CI 49384693764 — queued w chwili obserwacji, zgodność 49384693831 — success.
- Zachować odrębne prace #413 i #414; #414 obejmuje także workflow oraz porównanie lokalnych pakietów. Nie zastępować całego drzewa.

Odbiór AP-140 nadal częściowy: nie zinwentaryzowano wszystkich gałęzi, nie uzgodniono nowych PR ani wszystkich dowodów historycznych. Przed każdym scaleniem odświeżyć base/head, CI i porównać dokładne drzewa. Brak automatycznego zamykania PR, żadnej deklaracji ukończenia 0.43.10.

## Rozszerzenie inwentarza gałęzi

[Wykaz JSON](CLOSE_043_BRANCH_INVENTORY_20261214.json) zawiera 489 odczytanych gałęzi z pełnymi SHA oraz 20 otwartych PR. Strony: 100, 100, 100, 100, 89, 0. Nie stwierdzono powtarzających się nazw gałęzi; main nie zmienił się pomiędzy obserwacjami. Lista jest nieatomowa i nie zastępuje indywidualnej klasyfikacji historii, różnic i CI. AP-140 pozostaje PARTIAL.

## Aktualizacja obserwacji otwartych PR

[Rejestr porównania 21 PR](CLOSE_043_PR_REVIEW_20261214.json) zawiera dokładne head/base/merge-base, liczbę zmienionych plików i identyfikatory przebiegów CI. 13 PR zawartych w historii #441, 17 z zaliczonymi zaobserwowanymi kontrolami, 4 oczekujących na co najmniej jedną kontrolę. #441 zawiera dokładne head #434 i #414. Wszystkie head/base odświeżono przed zapisem. Nie utożsamiać sumy rozmiarów diff z liczbą unikalnych zmian; brak pełnego audytu historycznych gałęzi. Nie zmieniono statusów AP.
