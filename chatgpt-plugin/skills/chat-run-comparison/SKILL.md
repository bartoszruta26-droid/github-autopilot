---
name: chat-run-comparison
description: Porównaj szybkość i skuteczność AUTO z ręcznym wykonaniem zadania.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

Wybierz dwa udokumentowane przebiegi o tym samym celu, bazowym SHA, kryteriach odbioru i porównywalnym środowisku. Nie powtarzaj zapisów w celu pomiaru. Jeśli warunki są różne, wskaż różnice i nie ogłaszaj zwycięzcy.

Pokaż tabelę AUTO i ręcznie. Policz wywołania, ponowienia, ukończone zadania, testy, czas całkowity i sumę niepokrywających się okresów oczekiwania na CI. Przy pełnych danych odejmij oczekiwanie od czasu całkowitego. Dla brakujących pomiarów wpisz „brak danych”. Oszczędność procentową licz jako 100 × (ręcznie − AUTO) / ręcznie tylko dla dodatniej podstawy i równoważnego wyniku. Nie uogólniaj pojedynczej próby.
