# AP — przebieg finalizacji 0.39.x

Stan oparty na obserwowanych odczytach, nie deklaracja stabilności. Historyczny punkt odniesienia: wydanie prywatne 0.39.5-6, 48 plików, SHA-256 ZIP `3d4d5a84603f85f706e68b66bc1fbccb158d33c694470235677b197e106a98b1`. CI -6: 1254 testy, 19 pominiętych; weryfikacja archiwum i odczyt wydania. Dane historyczne tego akapitu nie opisują bieżącego wydania; aktualne dowody poniżej.

| AP | Stan | Kod | CI | Potwierdzony zakres | Pozostało |
|---|---|---|---|---|---|
| AP-001 | DONE | [326651a1](https://github.com/bartoszruta26-droid/github-autopilot/commit/326651a104fb4e7b3b2ca0e63f51cb0316bf4e5d) | [47216040504](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47216040504) | private release metadata, archive 48 hashes and 8 key path readbacks (manifest semantic) | — |
| AP-023 | PARTIAL | [fe7943b0](https://github.com/bartoszruta26-droid/github-autopilot/commit/fe7943b090b6e47e8ef831549699a467cc23de0d) | [47222565354](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47222565354) | nine regression tests, durable JSON and preserved pending execution | full recovery, compatibility and actual host/process crash evaluation |
| AP-024 | PARTIAL | [c08e5ca8](https://github.com/bartoszruta26-droid/github-autopilot/commit/c08e5ca8442f2f3a8fecd7b9830cfe15e8abe3a0) | [47223068321](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47223068321) | 12 streaming contract and real local Git object tests | actual authorized remote binary transport larger than inline policy |
| AP-020 | PARTIAL | [6e71872b](https://github.com/bartoszruta26-droid/github-autopilot/commit/6e71872bd41aa19c77212a9dbca75bd61f7fca9e) | [47223661168](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47223661168) | nine new tests including all 25 WAV profiles and 15 FLAC/MP3/AAC conversions; private bounded import | actual Polish Piper voice/model, prosody, license and listening evaluation |
| AP-021 | PARTIAL | [e9af9bc8](https://github.com/bartoszruta26-droid/github-autopilot/commit/e9af9bc8956c414e8c1dc047355f568b977c04ef) | [47224194230](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47224194230) | BWE fixture CI: 8/8 | licensed trained weights, genuine SoXR baseline and aligned speech samples, human listening and measured provider performance |

## Blokady i ograniczenia
- AP-002, AP-024: Per-provider export and large binary remote transport not verified; no paid generation performed.
- AP-004, AP-006, AP-010, AP-014, AP-015, AP-016, AP-025: Actual host scenario evidence and stable release gates remain open; historical ledger 337/375, 38 missing, 447 NOT_RUN unchanged.
- AP-018, AP-019: Browser tools exposed in Chat are read-only; no verified native Read Aloud export or BrowserAct Cloud job transport.
- AP-021, AP-022: No verified trained-model inference or hardware measurements in this run.

## Dalszy przebieg
- Verify latest exact CI if not yet confirmed
- Resolve source of actual Piper Polish model and license
- Test authorized artifact export without claiming inaccessible bytes
- Host runbook on authorized host and stable release gates

Nie zmieniono oryginalnych identyfikatorów, zależności, macierzy hosta ani reguł wydania. Nie licz testów ani commitów jako zakończonych pakietów AP. Nie powtarzaj niepotrzebnie generowania lub instalacji. Wszelkie pomiary syntetyczne pozostają oddzielone od hosta i wytrenowanych modeli.

## Integracja 0.39.8 — 2026-12-04

- [PR #43](https://github.com/bartoszruta26-droid/github-autopilot/pull/43): CI 47228508476 success po ponowieniu zależności audio.
- [PR #44](https://github.com/bartoszruta26-droid/github-autopilot/pull/44): CI 47228738936 success.
- [PR #45](https://github.com/bartoszruta26-droid/github-autopilot/pull/45): CI 47228914993 success.
- [PR #46](https://github.com/bartoszruta26-droid/github-autopilot/pull/46): CI 47230353563 success.
- Commit integracyjny `90af630cfa0d08dd6b4db7e96aa5e74e6654c9e2`; pełne drzewo porównane z sumą rozłącznych zmian. CI integracji i publikacja nie są jeszcze potwierdzone. Odczytana prywatna wersja: 0.39.5-7. AP-023 i AP-024 pozostają PARTIAL; AP-025 BLOCKED.

## Kandydat 0.39.9 — 2026-12-04

- [PR #47](https://github.com/bartoszruta26-droid/github-autopilot/pull/47), 0.39.8-1, SHA `25ca31efb782eecaa60fc111c24133e73cd665a2`, CI 47231328425 success.
- Audyt macierzy konkretnego kandydata: `5020f70e83b9e9e7db25abd4d70edeb60e3da905`, siedem nowych metod testowych; wymagane osobne CI 0.39.9-1. Historia E01–E447 pozostaje zachowana; brak deklaracji nowych PASS hosta. AP-025 BLOCKED do niezależnego potwierdzenia wszystkich wymaganych środowisk i kryteriów.

## Potwierdzone publikacje prywatne — 2026-12-04

PR #43–48 mają stan MERGED. Oba drzewa main po scaleniu są identyczne z drzewami kandydatów, których wymagane joby verify i bwe-cpu zakończyły się SUCCESS. Archiwa ZIP pochodzą z dokładnych artefaktów CI; sprawdzono CRC, SHA-256 i 49 sum plików każdego pakietu. Niezależny odczyt Plugin Creator potwierdził wersje, zakres USER/PRIVATE, 49 plików oraz odpowiednio 7 i 8 kluczowych ścieżek (manifesty porównano semantycznie). To nie jest pełna ewaluacja hosta. Prywatne identyfikatory konta i nowych wydań nie są kopiowane do publicznego repozytorium.

| Wersja | SHA kandydata | Commit scalający | CI | SHA-256 prywatnego ZIP | Odczyt wydania |
|---|---|---|---|---|---|
| 0.39.8-1 | 25ca31efb782eecaa60fc111c24133e73cd665a2 | 76369f5a3a44ffdb21804d72085d290f54bf3cc9 | 47231328425 | fc5311a80ecf09123118b74bb9cb5be849e3993b05b1eb9ce5d10fa415620b46 | VERIFIED |
| 0.39.9-1 | 9c07478113a723c19dd8c74e9a2e5f52a51107d3 | 84de69c2c919610fc2b2471dcedeabed8a37db34 | 47231872974 | dd5f5e172ccca92533570f66b81fba782de80de0fa43c9b91f637bb8311fbf8a | VERIFIED |

Historyczna prywatna wersja: **0.39.9-1** (prerelease). AP-023 i AP-024 pozostają PARTIAL, AP-025 BLOCKED. Brak przenoszenia historycznych PASS na nowe wydanie. Nie opublikowano publicznego wydania GitHub w tym przebiegu.

## Potwierdzona publikacja 0.39.9-2

- PR #51 scalony przez GitHub do 8372fdd7e8197c481e413e7f6274503a44c6e7f5; drzewo identyczne z kandydatem 840b0f39beca8487bfe83570afe54c9f301c33e3.
- CI [47271678943](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47271678943): verify oraz bwe-cpu SUCCESS. Artefakt 15812170944, CRC i SHA-256 zewnętrznego ZIP zweryfikowane; prywatny ZIP SHA-256 `21a1da837589815eeeb95f83fe43652a687395c882e5d027bf9c3101dd2a7722`.
- Wszystkie 52 pliki ZIP zgodne z sumami CI i blobami drzewa Git. Plugin Creator niezależnie potwierdził wersję 0.39.9-2, 52 pliki i 6 zmienionych ścieżek (manifesty semantycznie). Zakres USER/PRIVATE bez zmian.
- PR #49 i #50 MERGED, PR #41 CLOSED jako zastąpiony przez #51; jego HEAD jest przodkiem main. 96 pakietów AP z zachowanymi wcześniejszymi statusami. AP-073–075 PARTIAL; AP-025 BLOCKED. Brak nowych dowodów pełnej ewaluacji hosta i brak publikacji w publicznym katalogu.

## Potwierdzona publikacja 0.39.9-6

- Kandydat 067b04fca18dbe2ed54bc1176d2f8fe2e96b1bec, scalony PR #61: 64b03be28cbb7b80810fd00f78946cb617008ea0; zgodne drzewo 7732076b10dfd980634efb5f92cf665faec991bc.
- CI [47282274548](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47282274548) verify i bwe-cpu SUCCESS. Main [47282499131](https://github.com/bartoszruta26-droid/github-autopilot/actions/runs/47282499131): próba 1 przekroczyła limit pobierania zależności FFmpeg, próba 2 zakończona SUCCESS. Nie utożsamiać awarii infrastruktury z regresją kodu.
- Artefakt 15815658224; CRC, SHA-256 zewnętrznego ZIP i 74 sum plików oraz ich bloby Git sprawdzone. Prywatny ZIP SHA-256 `a3778a7cc73c6d27f4314c9c35b0ed016fd338bad1a63a30c73400e51f3cad60`.
- Niezależny odczyt Plugin Creator: 0.39.9-6, USER/PRIVATE, 74 pliki, 25 SKILL.md, osiem kluczowych ścieżek zgodnych (manifesty semantycznie), bez utraty wcześniejszych plików ani zmiany publicznej widoczności. AP-073–096 pozostają PARTIAL; AP-025 BLOCKED. Brak potwierdzenia rzeczywistego wykonania harmonogramu na nowym wydaniu.
