---
name: autonomous-task-loop
description: Continue a scoped authorized AutoPilot queue in one session with durable verification, recovery and budget-aware stopping.
---

## CHAT-WORK-EXECUTION-V2

Run in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO ×3 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions.

# Continuous execution profile — AP-077

The canonical github-batch-operator owns the single ACTIVE task, checkpoint, deadline, authorization and evidence. Use this profile for multi-unit execution within the current session; never create a second scheduler or claim autonomous background work.

1. 🤖 Recover the authoritative queue from its authorized location. Confirm scope, revision, full HEAD, access, deadline and outstanding writes before selecting any new mutation.
2. Prioritize unresolved ACTIVE or VERIFY items and reconcile uncertain writes. Select only READY work whose dependencies are satisfied; do not duplicate completed IDs.
3. Execute one meaningful unit, save the change in its designated branch with conditional update, independently read back the commit and content, then verify required tests and evidence. A commit alone does not establish DONE.
4. Update the same checkpoint and continue with the next safe authorized unit; if CI is pending, work only on an independent resource or isolated branch. Never overwrite the candidate being tested.
5. The user target is a goal, not a hard cap, unless the user expressly specifies one. Respect the fixed observed deadline, actual host limits, user stop and required platform confirmations. Do not invent elapsed time or a reason for stopping.
6. If a necessary tool or durable store is unavailable, state the affected capability and observed result, preserve the last verified state and continue independent work if permitted.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4. Keep secrets out of telemetry and checkpoints.

Acceptance scenarios: resume after lost response without duplicate write; preserve the deadline after restart; pending CI does not authorize another write to that ref; missing dependency blocks only dependent work; COMPLETE requires all scoped criteria. Real host execution needs independent observation.

## CI-WAIT-RESUME-V1
CI-WAIT-RESUME-V1: po zapisie i odczycie commitu utrzymuj zadanie VERIFY, zapisz dokładny SHA/ref, wymagane workflow/jobs, run/attempt, czas ostatniej obserwacji, deadline, licznik prób i nextCheckAt. Oczekujące CI nie stanowi samodzielnego powodu zakończenia. Domyślne pauzy 15/30/60 s, domyślnie do 40 odczytów, okno do 35 min w granicach wspólnego terminu; zachowaj jawny niższy lub zapisany limit, respektuj Retry-After i wspólny budżet i limit jednostki z aktualnego kanonicznego profilu (domyślnie 45 min i 480 s); nie resetuj deadline. Faktyczna pauza tylko przez zaobserwowany autoryzowany timer wykonawcy. Bez timera wykonaj niezależne READY zadanie na izolowanym ref i ponownie odczytaj CI przy najbliższej uzasadnionej okazji; nie udawaj pauzy ani nie wykonuj sztucznego spinu. Przed i po odczycie sprawdź HEAD/tree oraz kompletną, stabilną obserwację workflow i jobów. CI_PASS -> weryfikacja wszystkich kryteriów -> DONE -> wybór następnego zadania w tej samej sesji bez „kontynuuj”. CI_FAIL -> rzeczywiste logi, diagnoza i do trzech uzasadnionych prób naprawy w autoryzowanym zakresie; nie osłabiaj testów. Przy wyczerpaniu czasu/prób lub braku bezpiecznej operacji zapisz PENDING_CI, dokładny następny krok i nextCheckAt jeśli znany. Wznowienie poza sesją wyłącznie przez istniejący autoryzowany dostępny wykonawca; nie twórz harmonogramu ani nie obiecuj pracy w tle. Wszystkie komunikaty zgodnie z CLOCK-PREFIX-V2. Lokalny autopilot.ci_wait.wait_for_ci współpracuje z autoryzowanym czytnikiem GitHub, transportem gh i lokalnym runnerem. Nie jest transportem MCP ani dowodem działania hosta ChatGPT.

## DEFAULT-PROFILE-V2 / HOST-EXECUTION-CONTRACT-V6
Stosuj aktualny kanoniczny profil github-batch-operator. Pierwszy przebieg naprawczy, drugi i kolejne rozwojowe: jedna aktywna wersja × 12 prac × 12 zadań × do 12 merytorycznych commitów na zadanie. Jeden pierwotny termin (domyślnie 45 min, jawne ustawienie lub zapisany budżet ma pierwszeństwo), do 480 s na commit, VERBOSE po każdym rzeczywistym commicie z SHA, statusem readback/CI i następnym krokiem. Nie resetuj terminu, nie twórz sztucznych commitów; zachowaj checkpoint i kontynuuj w granicach zakresu i możliwości wykonawcy. Domyślne błędy przejściowe: do trzech prób, przerwy 5/15 s; błąd utrwalenia stanu nie jest błędem dostawcy. Brak rzeczywistego timera oznacza brak potwierdzonej pauzy.

PROFILE-SINGLE-AUTHORITY-V1: przed wyborem zadania odczytaj aktualny `github-batch-operator/references/default-profile.md` oraz `host-execution-contract.md` z tego samego potwierdzonego źródła. Nie twórz drugiej kolejki ani własnego budżetu; liczby tutaj nie uchylają jawnego profilu ani zapisanego checkpointu. CYCLIC-PASS-5-V1: gdy użytkownik żąda pięciu przebiegów z powtarzaniem do terminu, stosuj jedną aktywną wersję w każdym przebiegu, pięć przebiegów w cyklu i wspólny deadline; nie kończ na samej granicy cyklu, o ile istnieje gotowa praca i dostępne wykonanie.
