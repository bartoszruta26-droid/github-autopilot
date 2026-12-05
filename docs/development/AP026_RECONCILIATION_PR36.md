> Historical snapshot recovered on 2026-12-05 from commit `cf34e93a4191d1ce1174d108519229da94ac62db`, blob `0e2d2c9c82048eab4a613bc89c66f37c8e1dfeb6`. Original text below records observations from 2026-12-04; it is not the current queue, release status, authorization or live-host evidence. The canonical roadmap and current exact-head CI take precedence.

# AP-026 — uzgodnienie historycznego PR #36 z main

Status PARTIAL, przegląd 9/9 zmienionych ścieżek. Nie scalamy ani nie zamykamy historycznego PR bez autoryzacji.

Źródło: PR #36, head 4170b6d10e7b4e539693bbee8c29921e123e1df4, base c547609e2a99533054c1ea830cf913223aec49fa.
Cel: main 31265147bad8c0773a5736fa80a9b2d6c3fa5582.
Odczytano wszystkie 9 pełnych plików z obydwu przypiętych SHA. Różnice tekstowe nie są dowodem równoważności semantycznej.

| Ścieżka | Blob historyczny | Blob main | Decyzja |
|---|---|---|---|
| DEVELOPMENT_BACKLOG.md | 512dd82e3dcfb664f2bdb55ee7d5146f87014123 | 14e2da9fab129081bd425641ef213873fee8c3f9 | Zachować nowszą kolejkę i historyczne dowody |
| ROADMAP.md | adf32c931c88d107fbdd71a9701dad8b253e2449 | 3f62b639acc9d9c2b9b2603465403c1c1ed29d31 | Nie przywracać starej numeracji |
| autopilot/skill_audit.py | 346a208b13cdbb536df98818fec68ab9e225f9ef | d0fcd317037b45779f6553e351eaeae4f132ac37 | Nowsza walidacja ścieżek, JSON, grafu i frontmatter |
| autopilot/verbose.py | be890bdb4210297c385fd500e85c9c0c9e442dcb | 0a930b7983da5a482e16d808649bcd5538528af0 | Zachować VERBOSE/DEBUG 4, nie wracać do 3 |
| chatgpt-plugin/skills/github-batch-operator/SKILL.md | 35f9924af00a236ebf46e31a66522f6392acd02e | a5c29fc34f9c02f4eeb56a27e0940783e01634a5 | Zachować nowszą inicjalizację i profil |
| chatgpt-plugin/skills/github-batch-operator/references/reporting.md | d4918d6a0274bbeacf3a5ac1c2000c4d251682ba | f116ef64fc465b86d962875cc827f62e256e6d43 | Nie obniżać poziomu raportowania |
| docs/verification/HOST_EVALUATION.md | 68eaafc78b280a61a9f0e7141827be236f6de9ca | e0586fe522abf1e8487f2dcb241df0c0450f6402 | Zachować nową macierz, bez fikcyjnego PASS |
| tests/test_skill_audit.py | 7ebd4c0da9757b041d436d2cabd6f141351db22b | bb641126b4ee24dba2abbcccaca05da1883130f8 | Wszystkie niepuste linie starego pliku występują w aktualnym; nie jest to dowód semantyczny |
| tests/test_verbose.py | 424e36beb60740d5f34599771bfeebb3e681a7a4 | 16ce6fac5c56c50563e39b0ae5391c80f7bb6ce8 | Różnice dotyczą historycznych domyślnych wartości i limitów |

## EDGE-40

Weryfikacja obecności ID: EDGE-40-01..10, wszystkie 10/10 występują w docs/development/UNIFIED_ROADMAP_039_040.md na main. Nie oznacza to wykonania. Zachować pierwotne kryteria: audyt hosta, HardwareDetector, minimalny WebRuntime, rejestr modeli, audyt ONNX, benchmark tabletu, AndroidRuntime, ThermalManager/Fallback, integracja i bezpieczeństwo. Historyczny plan nie może zastąpić nowej numeracji Hybrid Engine.

## Wniosek

Bezpośrednie scalenie #36 jest niezalecane: starszy kod i dokumentacja częściowo zastąpione nowszymi. Nie przenosić zmian w ciemno. Kolejny krok: testy zgodności historycznych kryteriów i pełne CI na gałęzi uzgodnieniowej, osobna decyzja o zamknięciu/merge. AP-025/026 pozostają otwarte; AP-028/029 lokalne przygotowanie nie zastępuje ich akceptacji. Zapis nie stanowi dowodu wdrożenia na tablecie.

## AP-027 — dodatkowa regresja audytu
Na historycznie uzgodnionym kodzie testy wykazały pominięcie dziewięciu alternatywnych deklaracji name/description (spacje przed dwukropkiem i proste cudzysłowy) w nagłówku. Wymagamy kanonicznego zapisu, ale wykrywamy również proste aliasy jako potencjalną niejednoznaczność. Komentarze i zagnieżdżone metadane nie są deklaracjami top-level. RED 47415282469; osobna gałąź testowa. Nadal jest to konserwatywny skan tekstowy, nie pełny parser YAML ani gwarancja obsługi wszystkich alternatywnych składni.
