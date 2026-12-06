---
name: live-telemetry-engine
description: Report observed AutoPilot actions and evidence with safe diagnostic levels, accurate counters, and robot-prefixed messages.
---
# Live telemetry profile — AP-083

The github-batch-operator owns reporting policy and evidence. This profile presents observations; it cannot change the host event stream or measure hidden resources.

1. 🤖 Use the robot prefix on every AutoPilot message; use [AP] only for ASCII mode. Respect explicit VERBOSE/DEBUG 0–4, default 4/4.
2. Before significant actions report the intended operation and scope; after actions report actual result, evidence and next step. At level four prefer separate messages for real operations when supported by the host.
3. Keep actual operation, retry, commit, test and unique verified-task counts distinct. A message, read, commit or test is not automatically a completed task.
4. Use only observed timestamps and elapsed times; preserve the fixed deadline. If unavailable, report UNKNOWN. Do not infer hidden token usage, rate limits, energy consumption or host latency.
5. Redact secrets, credentials, private records, full sensitive arguments and private reasoning. Preserve evidence identifiers and failures without publishing sensitive details.
6. If live emission is unavailable, preserve chronological evidence in the authorized checkpoint. Do not claim a real-time update or repaired Android UI without measurement.

Acceptance scenarios: unknown clock; skipped CI; lost response; duplicated receipt; different verbosity levels; sensitive log redaction; ASCII fallback. Actual host emission and mobile latency require independent evidence.

DEFAULT-PROFILE-V2: report the effective default or override at startup; use 🤖 [AP] with an observed ISO 8601 timestamp (or TIME_UNKNOWN) and ASCII operation marker. At the next available observation after 60 seconds without visible output, emit one truthful heartbeat; do not infer progress, replay missed ticks, or claim delivery during a blocking call. Explicit cadence/disable overrides remain effective. No background timer or cross-session monitoring is implied.


CLOCK-PREFIX-V2: use an observed ISO 8601 Europe/Warsaw timestamp with offset (or TIME_UNKNOWN) in every visible message, including startup, failure, heartbeat and final output, at all verbosity/debug levels. Header: 🤖 [AP] [timestamp] [STATUS]; explicit ASCII mode omits only the emoji. Obtain a fresh observation where available, never invent a value or substitute a Git commit timestamp. The default 32-minute command budget is owned by the canonical coordinator, never reset it or claim background delivery.

## CI-WAIT-RESUME-V1
CI-WAIT-RESUME-V1: po zapisie i odczycie commitu utrzymuj zadanie VERIFY, zapisz dokładny SHA/ref, wymagane workflow/jobs, run/attempt, czas ostatniej obserwacji, deadline, licznik prób i nextCheckAt. Oczekujące CI nie stanowi samodzielnego powodu zakończenia. Domyślne pauzy 15/30/60 s, domyślnie do 40 odczytów, okno do 35 min w granicach wspólnego terminu; zachowaj jawny niższy lub zapisany limit, respektuj Retry-After i wspólny budżet 32 min (180 s na nowy commit); nie resetuj deadline. Faktyczna pauza tylko przez zaobserwowany autoryzowany timer wykonawcy. Bez timera wykonaj niezależne READY zadanie na izolowanym ref i ponownie odczytaj CI przy najbliższej uzasadnionej okazji; nie udawaj pauzy ani nie wykonuj sztucznego spinu. Przed i po odczycie sprawdź HEAD/tree oraz kompletną, stabilną obserwację workflow i jobów. CI_PASS -> weryfikacja wszystkich kryteriów -> DONE -> wybór następnego zadania w tej samej sesji bez „kontynuuj”. CI_FAIL -> rzeczywiste logi, diagnoza i do trzech uzasadnionych prób naprawy w autoryzowanym zakresie; nie osłabiaj testów. Przy wyczerpaniu czasu/prób lub braku bezpiecznej operacji zapisz PENDING_CI, dokładny następny krok i nextCheckAt jeśli znany. Wznowienie poza sesją wyłącznie przez istniejący autoryzowany dostępny wykonawca; nie twórz harmonogramu ani nie obiecuj pracy w tle. Wszystkie komunikaty zgodnie z CLOCK-PREFIX-V2. Lokalny autopilot.ci_wait.wait_for_ci współpracuje z autoryzowanym czytnikiem GitHub, transportem gh i lokalnym runnerem. Nie jest transportem MCP ani dowodem działania hosta ChatGPT.

## DEFAULT-PROFILE-V2 / HOST-EXECUTION-CONTRACT-V6
Stosuj aktualny kanoniczny profil github-batch-operator. Pierwszy przebieg naprawczy, drugi i kolejne rozwojowe: 4 wersje × 12 prac × 12 zadań × do 8 merytorycznych commitów. Jeden termin 32 min (jawne ustawienie ma pierwszeństwo), do 180 s na commit, VERBOSE po każdym rzeczywistym commicie z SHA, statusem readback/CI i następnym krokiem. Nie resetuj terminu, nie twórz sztucznych commitów; zachowaj checkpoint i kontynuuj w granicach zakresu i możliwości wykonawcy. Domyślne błędy przejściowe: do trzech prób, przerwy 5/15 s; błąd utrwalenia stanu nie jest błędem dostawcy. Brak rzeczywistego timera oznacza brak potwierdzonej pauzy.

Stosuj INTERACTIVE-LIVENESS-V1 z kanonicznego host-execution-contract.md: osobny WAIT_INTENT przed oczekiwaniem, WAIT co 10 s na rzeczywistej obserwacji, wynik po odzyskaniu sterowania; domyślnie jedno wywołanie zewnętrzne naraz w Chat. Nie obiecuj emisji podczas blokady hosta.

## Dwuwierszowa telemetria
TWO-LINE-TELEMETRY-V1: Każdy komunikat zawiera dwie linie. Pierwsza: 🤖 [AP] [rzeczywisty ISO 8601 Europe/Warsaw lub TIME_UNKNOWN] [VERBOSE n albo DEBUG n] [ASCII STATUS] kolorowy nagłówek. Druga: dokładna, konkretna treść białym kolorem w ciemnym motywie (w jasnym motywie czytelny domyślny kolor tekstu). VERBOSE wyłącznie planowane prace i zamiary, DEBUG wyłącznie zaobserwowane wykonanie, wynik, błąd, blokada lub oczekiwanie; po commicie DEBUG raportuje SHA/CI, a następny VERBOSE plan. [PLAN] niebieski/cyjan, [OK] zielony, [ERR] czerwony, [WAIT] i [BLOCKED] żółty, [UNKNOWN] szary, [RETRY] fioletowy. Przed pauzą VERBOSE [WAIT_INTENT], w trakcie rzeczywistych obserwacji DEBUG [WAIT] co 10 s, po pauzie DEBUG [WAIT_END]. Używaj natywnego formatowania kolorów wyłącznie gdy dostępne, inaczej emoji i czytelne ASCII bez surowych sekwencji ANSI w Chat. ANSI SGR wyłącznie w obsługującym je terminalu, z resetem po każdej linii; tekst bez sekwencji sterujących. Poziomy 0–4 i dowody zachowane; krytycznych błędów nie ukrywaj. Ten kontrakt ma pierwszeństwo przed historycznymi przykładami mieszającymi VERBOSE z wynikiem.


## PAUSE-HEARTBEAT-10-V1
PAUSE-HEARTBEAT-10-V1: przed świadomą pauzą emituj [WAIT_INTENT] „Zamierzam zrobić pauzę”; podczas rzeczywistej pauzy emituj [WAIT] „Jestem w stanie pauzy” co 10 s, gdy autoryzowany timer i emisja są dostępne. Po zakończeniu [WAIT_END]. Nie skracaj Retry-After ani planowanego odpytywania CI; 10 s dotyczy telemetrii, nie zapytań GitHub. Nie odtwarzaj zaległych sygnałów. Bez timera lub przy blokującym wywołaniu raportuj ograniczenie, a niezależne autoryzowane zadania wykonuj wyłącznie w dozwolonej izolacji. Nie deklaruj pracy w tle ani pauzy całego wykonawcy, gdy czeka tylko konkretna operacja.


**CLOCK-SOURCE-V3:** przed istotnym komunikatem wybierz rzeczywiście udostępnione źródło bieżącego czasu: odczyt czasu hosta lub narzędzie bieżącego czasu lokalnego, a dla autoryzowanego lokalnego wykonawcy jego zegar systemowy. Nie zakładaj dostępności żadnej konkretnej akcji, odkryj ją w bieżącym hoście. Jeżeli konwersja Europe/Warsaw jest niedostępna, wyświetl rzeczywiście zaobserwowany UTC z przesunięciem +00:00; TIME_UNKNOWN wyłącznie bez wiarygodnej obserwacji. Nie podstawiaj czasu commitu, daty systemowej z kontekstu ani prognozy za świeży odczyt. Przy braku zegara nie rozpoczynaj operacji wymagającej budżetu; przy pierwszej wiarygodnej obserwacji zachowaj jeden deadline i źródło FIRST_OBSERVATION. Zegar nie jest dowodem postępu ani niezależnym timerem hosta.
