---
name: scheduler-recovery
description: Recover an authorized scheduled or delegated AutoPilot task from actual run observations and durable checkpoints while respecting host capabilities.
---

## CHAT-ONLY-EXECUTION-V1

Operate only in the current ordinary Chat conversation. Do not start, switch to, delegate to, resume or require Work, Computer Use, Codex or a separate agent session. A product policy of CHAT does not by itself prove that the current execution mode is ordinary Chat; if the host explicitly identifies another mode, stop this skill and ask the user to return to Chat. Use only directly exposed, authorized tools in this conversation. DIRECT_GITHUB is available only through the actual GitHub connector, and every write requires scoped authorization and independent readback. A missing tool is BLOCKED for dependent work, not permission to move to another mode. Continue only independent authorized tasks. Preserve the canonical queue, checkpoints, review gates, user-specified limits and telemetry; report observed progress only, with no background execution, fabricated parallelism, or implied wall-clock guarantee. Work/local-worker/browser-only sections below or in references are retained for documentation and are inactive under this profile. Package inspection is not proof of native skill activation; distinguish READ_OK from SKILL_READ_FAILED. This profile governs execution mode, without weakening authorization or acceptance criteria.

# Scheduled recovery profile — AP-082

Use when an observed scheduled or delegated run starts, stalls, or resumes. The github-batch-operator owns the queue and execution budget. This skill does not create schedules, poll between sessions or activate plugins by mentioning names.

1. 🤖 Identify the actual run, scheduled target, authorized scope, current host capabilities and source of checkpoint evidence. Distinguish NATIVE, verified FALLBACK, DIRECT_GITHUB and BLOCKED.
2. Reconcile outstanding operations and previous receipts before assigning work. Absence of a commit alone does not establish that a run never started or failed.
3. Preserve operation identity, observed timestamps, deadline and retry counts; do not renew a deadline merely because the session restarted.
4. If a necessary integration is missing, perform the bounded discovery and verified fallback specified by the canonical contract. Do not claim another session was created.
5. Continue available authorized work; preserve independent task outcomes. Actual schedule mutation, additional execution or external delegation requires the respective authorized host capability and consent.
6. Report observed last progress, missed or unknown state, and the next concrete operation. Never promise background monitoring, automatic wake-up or unobserved recurrence.

Use 🤖 or [AP], VERBOSE/DEBUG 0–4, default 4/4.

Acceptance scenarios: unavailable native skill, no observed run, lost checkpoint, pending write, stale lease, and exhausted retry budget. Verify real scheduled-host behavior separately.

Before a final report apply EXECUTION-GATE-V5: zero verified units is an observation, not a stop reason. Successful audit and PR reads require selection and reading of the first concrete target file when authorized work remains. Use scheduled_run_decision when available or apply the equivalent textual procedure. A missing native skill does not block independent authorized work. Do not invent a stop reason or duplicate writes.

## CI-WAIT-RESUME-V1
CI-WAIT-RESUME-V1: po zapisie i odczycie commitu utrzymuj zadanie VERIFY, zapisz dokładny SHA/ref, wymagane workflow/jobs, run/attempt, czas ostatniej obserwacji, deadline, licznik prób i nextCheckAt. Oczekujące CI nie stanowi samodzielnego powodu zakończenia. Domyślne pauzy 15/30/60 s, domyślnie do 40 odczytów, okno do 35 min w granicach wspólnego terminu; zachowaj jawny niższy lub zapisany limit, respektuj Retry-After i wspólny budżet i limit jednostki z aktualnego kanonicznego profilu (domyślnie 45 min i 480 s); nie resetuj deadline. Faktyczna pauza tylko przez zaobserwowany autoryzowany timer wykonawcy. Bez timera wykonaj niezależne READY zadanie na izolowanym ref i ponownie odczytaj CI przy najbliższej uzasadnionej okazji; nie udawaj pauzy ani nie wykonuj sztucznego spinu. Przed i po odczycie sprawdź HEAD/tree oraz kompletną, stabilną obserwację workflow i jobów. CI_PASS -> weryfikacja wszystkich kryteriów -> DONE -> wybór następnego zadania w tej samej sesji bez „kontynuuj”. CI_FAIL -> rzeczywiste logi, diagnoza i do trzech uzasadnionych prób naprawy w autoryzowanym zakresie; nie osłabiaj testów. Przy wyczerpaniu czasu/prób lub braku bezpiecznej operacji zapisz PENDING_CI, dokładny następny krok i nextCheckAt jeśli znany. Wznowienie poza sesją wyłącznie przez istniejący autoryzowany dostępny wykonawca; nie twórz harmonogramu ani nie obiecuj pracy w tle. Wszystkie komunikaty zgodnie z CLOCK-PREFIX-V2. Lokalny autopilot.ci_wait.wait_for_ci współpracuje z autoryzowanym czytnikiem GitHub, transportem gh i lokalnym runnerem. Nie jest transportem MCP ani dowodem działania hosta ChatGPT.

## DEFAULT-PROFILE-V2 / HOST-EXECUTION-CONTRACT-V6
Stosuj aktualny kanoniczny profil github-batch-operator. Pierwszy przebieg naprawczy, drugi i kolejne rozwojowe: jedna aktywna wersja × 12 prac × 12 zadań × do 12 merytorycznych commitów na zadanie. Jeden pierwotny termin (domyślnie 45 min, jawne ustawienie lub zapisany budżet ma pierwszeństwo), do 480 s na commit, VERBOSE po każdym rzeczywistym commicie z SHA, statusem readback/CI i następnym krokiem. Nie resetuj terminu, nie twórz sztucznych commitów; zachowaj checkpoint i kontynuuj w granicach zakresu i możliwości wykonawcy. Domyślne błędy przejściowe: do trzech prób, przerwy 5/15 s; błąd utrwalenia stanu nie jest błędem dostawcy. Brak rzeczywistego timera oznacza brak potwierdzonej pauzy.

PROFILE-SINGLE-AUTHORITY-V1: przed wyborem zadania odczytaj aktualny `github-batch-operator/references/default-profile.md` oraz `host-execution-contract.md` z tego samego potwierdzonego źródła. Nie twórz drugiej kolejki ani własnego budżetu; liczby tutaj nie uchylają jawnego profilu ani zapisanego checkpointu. CYCLIC-PASS-5-V1: gdy użytkownik żąda pięciu przebiegów z powtarzaniem do terminu, stosuj jedną aktywną wersję w każdym przebiegu, pięć przebiegów w cyklu i wspólny deadline; nie kończ na samej granicy cyklu, o ile istnieje gotowa praca i dostępne wykonanie.
