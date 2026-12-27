---
name: chat-change-summary
description: Co zmieniło się od ostatniego raportu? Porównaj zmiany w repozytorium i CI.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

Ustal repozytorium, gałąź, SHA i stan CI z ostatniego potwierdzonego raportu. Pobierz bieżący SHA i wyniki dla niego. Gdy brakuje bazy, podaj bieżący stan i poproś o punkt odniesienia bez zgadywania zmian.

Przy równym SHA pomiń diff i pokaż tylko zmianę CI lub „brak zmian” przy zgodnych danych. Przy różnych SHA porównaj historię i pliki. Wskaż rozbieżne gałęzie lub niepełny diff. Powiąż nową regresję z poprzednim sukcesem tego samego testu. Oddziel nieznany stan od błędu. Zwróć zakres SHA, nowe wyniki i blokady wraz z odnośnikami. Nie uruchamiaj kolejnego przebiegu.
