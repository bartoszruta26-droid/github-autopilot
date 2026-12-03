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
