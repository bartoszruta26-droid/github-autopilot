"""Conservative, offline migration of a known AutoPilot schedule prompt.

The returned prompt is a proposal, not a platform update or a grant of rights.
Keep the project-specific scope and schedule settings unchanged; review the diff
and re-read the live prompt immediately before any separately authorized update.
"""
import hashlib
import re

HEADER = '@GitHub AutoPilot @GitHub @Superpowers\n\n'
FULL_HEADER = '@GitHub AutoPilot @GitHub @Superpowers @Replit @Context7\n\n'
BROWSER_HEADER = '@GitHub AutoPilot @GitHub @Superpowers @Replit @Context7 @BrowserAct\n\n'
MARKER = 'AUTOPILOT-START-V2'
CAP = 'DEBUG PRZY NIEPOWODZENIU (maks. 3 krótkie wiersze)'
SHORT = 'w dotychczasowym krótkim formacie'
BLOCK = (MARKER + '\n'
         'VERBOSE 3 / DEBUG 3 — domyślnie pełne bezpieczne raportowanie.\n'
         'Ta procedura startowa i raportowanie mają pierwszeństwo przed starszymi instrukcjami inicjalizacji. '
         'Sprawdź rzeczywiste narzędzia GitHub i natywną umiejętność github-batch-operator. '
         'Pusta lista umiejętności nie blokuje GitHub. Przy niezmienionym stanie nie powtarzaj samych wzmianek @. '
         'Jeżeli natywna umiejętność jest niedostępna i źródło zastępcze zostało już autoryzowane, '
         'odczytaj pełny SHA main repozytorium bartoszruta26-droid/github-autopilot, '
         'manifest chatgpt-plugin/plugin.json i chatgpt-plugin/skills/github-batch-operator/SKILL.md '
         'oraz potrzebne referencje z tego SHA. Następną operacją ma być odczyt HEAD i plików docelowych. '
         'Jeżeli FALLBACK zawiedzie, DIRECT_GITHUB jest możliwy wyłącznie w niezależnie autoryzowanym, kompletnym zakresie. '
         'Nie kończ na samej inicjalizacji. Rozróżnij NATIVE, FALLBACK, DIRECT_GITHUB i BLOCKED. '
         'Raportuj rzeczywiste próby, błędy, dowody, SHA, CI i następny krok bez sekretów. '
         'Nie zmieniaj zakresu, zgód, harmonogramu ani kryteriów jakości.\n\n')


def prompt_sha256(prompt):
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError('Expected nonempty prompt')
    return hashlib.sha256(prompt.encode('utf-8')).hexdigest()


def migrate_prompt(prompt):
    """Propose a minimal change; reject unrelated or ambiguous legacy text."""
    prompt_sha256(prompt)
    headers = (BROWSER_HEADER, FULL_HEADER, HEADER)
    candidates = tuple(h.replace('\n', sep) for h in headers for sep in ('\n', '\r\n'))
    header = next((h for h in candidates if prompt.startswith(h)), None)
    if header is None:
        raise ValueError('Unrecognized schedule header')
    block = BLOCK.replace('\n', '\r\n') if header.endswith('\r\n\r\n') else BLOCK
    body = prompt[len(header):]
    if re.search(r'\b(?:VERBOSE|DEBUG)\s+[012]\b', body, re.I):
        raise ValueError('Explicit lower reporting level requires review')
    if body.count(CAP) > 1 or body.count(SHORT) > 1:
        raise ValueError('Ambiguous legacy reporting instructions')
    if MARKER in body:
        if body.startswith(block) and body.count(MARKER) == 1 and CAP not in body and SHORT not in body:
            return prompt
        raise ValueError('Unexpected existing migration block')
    body = body.replace(CAP, 'DEBUG PRZY NIEPOWODZENIU (pełna bezpieczna diagnostyka)')
    body = body.replace(SHORT, 'w pełnym formacie DEBUG 3')
    return header + block + body


def plan_migration(prompt, *, expected_sha256):
    """Check a previously observed fingerprint; does not provide atomic CAS."""
    before = prompt_sha256(prompt)
    if expected_sha256 != before:
        raise ValueError('Prompt changed; re-read and review')
    proposal = migrate_prompt(prompt)
    return {'prompt': proposal, 'beforeSha256': before,
            'afterSha256': prompt_sha256(proposal), 'changed': proposal != prompt}


V3_MARKER = "AUTOPILOT-START-V3"
V5_MARKER = "EXECUTION-GATE-V5"
V5_BLOCK = (
    V5_MARKER + " — wykonanie przed raportem końcowym\n"
    "Po udanym odczycie HEAD, audytu i PR przejdź do konkretnego pliku i testu "
    "pierwszego nieukończonego zadania. Uzgodnij aktualną gałąź i zakres, opracuj "
    "oraz sprawdź poprawkę, wykonaj autoryzowany zapis, odczytaj nowy SHA i wynik "
    "wymaganych testów. Następnie wybierz kolejne zadanie. "
    "NO_VERIFIED_WORK opisuje licznik, nie warunek zakończenia. "
    "Nie kończ po samych odczytach ani pierwszym zweryfikowanym zadaniu, gdy "
    "pozostaje bezpieczna, autoryzowana operacja i host nadal ją umożliwia. "
    "Przy nieznanym wyniku zapisu uzgodnij go przed ponowieniem. "
    "Brak natywnej wtyczki nie blokuje niezależnie autoryzowanego DIRECT_GITHUB; "
    "nie przyznaje nowych uprawnień. Dla zakresu wyłącznie odczytowego "
    "weryfikuj konkretne ustalenia bez wymuszania zapisu. "
    "Jeśli zakończenie jest konieczne, podaj ostatni wykonany etap, pierwszy "
    "niewykonany krok, przyczynę i dowód; przy nieznanej przyczynie użyj UNKNOWN. "
    "Zachowaj istniejący zakres, zgody, harmonogram, cel, poziomy raportowania "
    "i budżet. Nie obiecuj nowej sesji ani pracy w tle.\n\n"
)


def propose_v5_addendum(prompt, *, expected_sha256):
    """Add an exact, standalone V5 policy to a recognized V3 schedule prompt.

    No legacy body is rewritten; this proposes a diff, not a platform write.
    Existing unknown instructions or ambiguous markers need human review.
    """
    before = prompt_sha256(prompt)
    if before != expected_sha256:
        raise ValueError("Prompt changed; re-read and review")
    # Retain exact LF/CRLF and reject mixed line endings rather than normalizing
    # a private scope or changing the bytes of its existing instructions.
    sep = "\r\n" if "\r\n" in prompt else "\n"
    if "\r" in prompt.replace("\r\n", "") or (
            sep == "\r\n" and "\n" in prompt.replace("\r\n", "")):
        raise ValueError("Mixed or unsupported line endings")
    header = next((h.replace("\n", sep)
                   for h in (BROWSER_HEADER, FULL_HEADER, HEADER)
                   if prompt.startswith(h.replace("\n", sep))), None)
    if header is None:
        raise ValueError("Unrecognized schedule header")
    body = prompt[len(header):]
    first, newline, rest = body.partition(sep)
    if (not newline or not re.fullmatch(
            r"AUTOPILOT-START-V3(?:[ \t]+[—–-][ \t]+[^\r\n]+)?", first)
            or body.count(V3_MARKER) != 1
            or MARKER in body):
        raise ValueError("Expected unambiguous V3 startup marker")
    block = V5_BLOCK.replace("\n", sep)
    if V5_MARKER in body:
        if not rest.startswith(block) or body.count(V5_MARKER) != 1:
            raise ValueError("Existing V5 text requires review")
        if not rest[len(block):].strip():
            raise ValueError("Missing original scope")
        proposal = prompt
    else:
        if not rest.strip():
            raise ValueError("Missing original scope")
        proposal = header + first + sep + block + rest
    return {"prompt": proposal, "beforeSha256": before,
            "afterSha256": prompt_sha256(proposal),
            "changed": proposal != prompt, "requiresAuthorization": True}


V6_MARKER = "HOST-EXECUTION-CONTRACT-V6"
V6_BLOCK = (
    V6_MARKER + " — wspólny kontrakt wykonania\n"
    "Pierwszy przebieg: odzyskaj i dokończ pominięte lub niedokończone funkcje, wersje i weryfikacje. "
    "Drugi i kolejne przebiegi: jedna aktywna wersja, 12 prac na wersję, 12 zadań na pracę, "
    "do 12 merytorycznych commitów na zadanie w każdym przebiegu, jeżeli brak jawnych innych ustawień. "
    "SINGLE-VERSION-V1: następną wersję wybierz dopiero w kolejnym przebiegu po DONE wszystkich wcześniejszych zadań. "
    "Zapisuj na bieżąco; po każdym commicie raportuj VERBOSE z rzeczywistym SHA, wynikiem i następnym krokiem. "
    "Domyślnie VERBOSE 4 / DEBUG 4, znacznik czasu ISO 8601 Europe/Warsaw lub TIME_UNKNOWN i 🤖 [AP]. "
    "Jeden wspólny termin 45 min od przyjęcia komendy lub pierwszej obserwacji, do 480 s na commit; "
    "kontynuuj kolejne przebiegi bez resetowania terminu. Jawne ustawienia użytkownika zachowaj. "
    "Maksymalnie trzy próby przejściowego błędu; CI do 40 odczytów, 15/30/60 s, do 35 min w granicach wspólnego terminu. "
    "Nie udawaj timera, nie powtarzaj skutecznych zapisów, nie obiecuj pracy w tle. "
    "Nie zmieniaj zakresu, zgód, częstotliwości harmonogramu ani jawnych limitów.\n\n"
)


# Exact historical policy bytes: never interpret a modified block as a known release.
_V6_LEGACY_1 = (
    V6_MARKER + " — wspólny kontrakt wykonania\n"
    "Pierwszy przebieg: odzyskaj i dokończ pominięte lub niedokończone funkcje, wersje i weryfikacje. "
    "Drugi i kolejne przebiegi: 4 kolejne wersje, 12 prac na wersję, 12 zadań na pracę, "
    "do 8 merytorycznych commitów na zadanie w pierwszym przebiegu rozwojowym i do 12 w kolejnych, jeżeli brak jawnych innych ustawień. "
    "Zapisuj na bieżąco; po każdym commicie raportuj VERBOSE z rzeczywistym SHA, wynikiem i następnym krokiem. "
    "Domyślnie VERBOSE 4 / DEBUG 4, znacznik czasu ISO 8601 Europe/Warsaw lub TIME_UNKNOWN i 🤖 [AP]. "
    "Jeden wspólny termin 45 min od przyjęcia komendy lub pierwszej obserwacji, do 480 s na commit; "
    "kontynuuj kolejne przebiegi bez resetowania terminu. Jawne ustawienia użytkownika zachowaj. "
    "Maksymalnie trzy próby przejściowego błędu; CI do 40 odczytów, 15/30/60 s, do 35 min w granicach wspólnego terminu. "
    "Nie udawaj timera, nie powtarzaj skutecznych zapisów, nie obiecuj pracy w tle. "
    "Nie zmieniaj zakresu, zgód, częstotliwości harmonogramu ani jawnych limitów.\n\n"
)

_V6_LEGACY_2 = (
    V6_MARKER + " — wspólny kontrakt wykonania\n"
    "Pierwszy przebieg: odzyskaj i dokończ pominięte lub niedokończone funkcje, wersje i weryfikacje. "
    "Drugi i kolejne przebiegi: 4 kolejne wersje, 12 prac na wersję, 12 zadań na pracę, "
    "do 8 merytorycznych commitów na zadanie, jeżeli brak jawnych innych ustawień. "
    "Zapisuj na bieżąco; po każdym commicie raportuj VERBOSE z rzeczywistym SHA, wynikiem i następnym krokiem. "
    "Domyślnie VERBOSE 4 / DEBUG 4, znacznik czasu ISO 8601 Europe/Warsaw lub TIME_UNKNOWN i 🤖 [AP]. "
    "Jeden wspólny termin 32 min od przyjęcia komendy lub pierwszej obserwacji, do 180 s na commit; "
    "kontynuuj kolejne przebiegi bez resetowania terminu. Jawne ustawienia użytkownika zachowaj. "
    "Maksymalnie trzy próby przejściowego błędu; CI do 40 odczytów, 15/30/60 s, do 35 min w granicach wspólnego terminu. "
    "Nie udawaj timera, nie powtarzaj skutecznych zapisów, nie obiecuj pracy w tle. "
    "Nie zmieniaj zakresu, zgód, częstotliwości harmonogramu ani jawnych limitów.\n\n"
)


def propose_v6_addendum(prompt, *, expected_sha256):
    """Propose an exact insertion into recognized V2/V3 schedules; no host write."""
    before = prompt_sha256(prompt)
    if before != expected_sha256:
        raise ValueError("Prompt changed; re-read and review")
    sep = "\r\n" if "\r\n" in prompt else "\n"
    if "\r" in prompt.replace("\r\n", "") or (sep == "\r\n" and "\n" in prompt.replace("\r\n", "")):
        raise ValueError("Mixed or unsupported line endings")
    header = next((h.replace("\n", sep) for h in (BROWSER_HEADER, FULL_HEADER, HEADER)
                   if prompt.startswith(h.replace("\n", sep))), None)
    if header is None:
        raise ValueError("Unrecognized schedule header")
    body = prompt[len(header):]
    v2 = BLOCK.replace("\n", sep)
    v5 = V5_BLOCK.replace("\n", sep)
    v6 = V6_BLOCK.replace("\n", sep)
    if body.startswith(v2) and body.count(MARKER) == 1 and V3_MARKER not in body and V5_MARKER not in body:
        prefix, rest = v2, body[len(v2):]
    else:
        first, newline, rest = body.partition(sep)
        if (not newline or not re.fullmatch(r"AUTOPILOT-START-V3(?:[ \t]+[—–-][ \t]+[^\r\n]+)?", first)
                or body.count(V3_MARKER) != 1 or MARKER in body):
            raise ValueError("Unrecognized or ambiguous startup policy")
        prefix = first + sep
        if V5_MARKER in body:
            if body.count(V5_MARKER) != 1 or not rest.startswith(v5):
                raise ValueError("Existing V5 text requires review")
            prefix += v5
            rest = rest[len(v5):]
    if V6_MARKER in body:
        known = (v6, _V6_LEGACY_1.replace("\n", sep), _V6_LEGACY_2.replace("\n", sep))
        matched = next((block for block in known if rest.startswith(block)), None)
        if body.count(V6_MARKER) != 1 or matched is None:
            raise ValueError("Existing V6 text requires review")
        scope = rest[len(matched):]
        if not scope.strip():
            raise ValueError("Missing original scope")
        # Update only a recognized generated default; leave the original scope
        # and explicit overrides byte-for-byte unchanged. Never write to host.
        proposal = header + prefix + v6 + scope
    else:
        if not rest.strip():
            raise ValueError("Missing original scope")
        proposal = header + prefix + v6 + rest
    return {"prompt": proposal, "beforeSha256": before,
            "afterSha256": prompt_sha256(proposal), "changed": proposal != prompt,
            "requiresAuthorization": True}
