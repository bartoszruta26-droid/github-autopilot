# Public release preparation — 0.39.5 candidate (DRAFT, NOT SUBMISSION READY)

The private installation remains unchanged until explicitly published. This is a separate public candidate overlay; no submission or change of audience is authorized by building it.

## Confirmed technical scope
Skills-only plugin; no own MCP server or backend. It relies on separately available GitHub tools and optional integrations. It does not grant GitHub permissions or install other plugins. The Python helpers are developer tooling, not automatic host code. Public repository and Apache-2.0 license were confirmed by GitHub API. The publisher identity in the existing manifest is not proof of verification.

## Draft listing
See listing-draft.json: English listing, Developer Tools category, three concise start prompts, five review prompts and release notes. The public candidate is separate from the private manifests and keeps existing author data pending verified identity. The public repository is a candidate website; GitHub Issues is a candidate support channel, subject to publisher confirmation and anonymous access/content checks. No unverified URL is placed in the manifest.

## Missing before submission
- Confirm verified individual or business publisher and public support arrangements.
- Verify four public HTTPS pages: website, support, privacy policy and terms of service. The repository and issue tracker are possible website/support pages; privacy and terms are not confirmed. Draft policy only after the publisher confirms actual data collection, use, sharing, retention, deletion and support practices. Do not invent commitments.
- Confirm country targeting and commerce declaration. No values are inferred.
- Convert supplied logo.svg to a square PNG (at least 256 px and at most 5 MiB), check actual file and appearance on light/dark backgrounds. Supply it with --logo-png.
- Confirm public-host access to separately connected GitHub and optional integrations; no fabricated MCP endpoint or private binding. If a concrete required MCP endpoint is needed, resolve it before submission.
- Verify practical scenarios scenariusze z references/evaluation.md, including new chats, Android, and scheduled sessions; run controlled A/B comparisons. Unit tests are not host integration evidence.
- Complete public submission portal validation, domain/developer verification and attestations by the authorized publisher. Skills-only plugins do not require own-MCP review cases, a demo recording or reviewer credentials.
- No public upload, review submission or publication has been performed.

## Reproducible candidate
Run from the repository root:

    python publication/prepare_public.py --output .autopilot-state/github-autopilot-public-DRAFT.zip

Optional: --logo-png path/to/verified-logo.png. This is a deliberately incomplete draft ZIP, never a submission-ready package. The script does not mutate private source, submit, or claim to verify URLs. Inspect the package and resolve every blocker before portal upload. The publisher must review legal terms independently.

## Porównanie lokalnych źródeł prywatnej wtyczki

Jeżeli poprzedni i bieżący pakiet pokazują tę samą wersję, porównaj zawartość, nie sam numer. Z katalogu głównego repozytorium uruchom porównanie dwóch zaufanych, lokalnych katalogów. Polecenie nie przyjmuje plików ZIP ani URL-i:

    python -m publication.compare_local_sources chatgpt-plugin /ścieżka/do/lokalnego-eksportu

Pierwszy katalog to oczekiwane źródło ze sprawdzonego commitu, drugi to katalog faktycznie wyeksportowany. Raport JSON rozróżnia pliki nowe (`added`), brakujące (`missing`) i o zmienionej treści (`changed`).

| Kod wyjścia | Co oznacza |
| --- | --- |
| 0 | Porównane pliki mają identyczną zawartość. |
| 1 | Katalogi są poprawne, ale ich zawartość się różni. |
| 2 | Brak katalogu, niepoprawne źródło lub różne nazwy wtyczki; nie potwierdzono porównania. |

Raport `LOCAL_SOURCE_TREES_ONLY` nie odczytuje aktywnej instalacji w ChatGPT, nie zmienia wtyczki i nie potwierdza publikacji ani działania w innym czacie. Jeżeli nie masz eksportu konkretnej wersji, pozostaw zgodność instalacji jako niezweryfikowaną.

## Private package integrity — 0.39.4
`prepare_private.py` rejects duplicate manifest keys, non-finite JSON constants, nested hidden files and output symlinks. It builds and verifies a temporary ZIP in the destination directory before atomic replacement; a failed build or readback leaves the previous package intact. This is local file integrity, not a publication receipt or a cross-process lock.

## Public draft integrity — 0.39.5 development
The public overlay now applies strict manifest JSON parsing and checks source manifest name, version and interface equality before overlaying the public listing. It rejects hidden files except the required compatibility manifest, and rejects an output symlink. It verifies ZIP inventory, duplicate entries and byte-for-byte contents in a temporary archive before replacing the destination. A failed verification preserves the previous draft. This is local artifact integrity only; submission blockers remain unchanged.

## 0.39.5 — source inventory and metadata consistency
Both builders use the same allowlisted regular-file inventory and reject symlinks, nonregular entries and missing skills before parsing manifests. The primary and compatibility manifests must agree on a nonblank string name, stable numeric version X.Y.Z and object interface. Public listing sections must be objects and release notes must match the candidate version. The inventory assumes a trusted source directory, not concurrent adversarial filesystem modification. This is a package-integrity check, not authorization or public listing readiness.

## 0.39.5 — public listing fields and PNG framing
Public titles and descriptions must be nonblank strings within their size limits; default prompts must be a distinct list of one to three strings without control characters or @, and review prompts must be a nonempty string list. PNG inputs require a complete square image container with valid IHDR, chunk CRCs, palette constraints, contiguous nonempty IDAT and exact IEND; unknown critical chunks and trailing bytes are rejected. This validates framing only, not decoded pixels or portal approval. Publisher, verified URLs, commerce, host evidence and attestations remain separate gates.

## 0.39.5 — bounded PNG scanline verification
Logo reads reject symlinks/nonregular sources and are limited to 5 MiB plus one sentinel byte. IDAT is decompressed with an exact expected filtered scanline layout (including Adam7 and indexed formats), a 64 MiB decoded data budget, zlib end-of-stream checks and valid filter bytes. This deliberately conservative resource cap is a local builder policy, not a portal specification. The builder does not unfilter/render pixels or validate every ancillary chunk's semantics; public portal validation remains independent.

## 0.39.5 — portable archive member names
Both builders reject nonportable path components (including backslashes, Windows-reserved punctuation/device names, trailing spaces/dots, ASCII controls and surrogate code points), canonical Unicode/case collisions, and file/directory conflicts. This conservative policy is for package portability, not a guarantee of extraction on every platform. Source inventory is validated before reading regular-file contents, and public overlay is checked again. The public output cannot replace the input listing or logo. Failed validation preserves the previous ZIP and source inputs.

## 0.39.5 — reproducible public draft and content receipt
Both builders use the same deterministic ZIP writer: sorted member order, fixed 1980 timestamp, Unix regular-file mode 0644 and explicit DEFLATE level 9. Verification checks CRC, inventory and exact member bytes before atomic replacement. The public draft now returns SHA-256 of the resulting archive and each actual overlaid member (including supplied logo), without changing its DRAFT_NOT_SUBMISSION_READY status. Identical inputs and a compatible Python/zlib implementation give reproducible archives; cross-version compressor equality is not asserted. A digest is not a signature, portal validation or publication receipt.

## 0.39.5 — dowód źródła artefaktów CI
Zadanie verify zachowuje source-provenance.json z obserwowanym HEAD, drzewem, run ID, próbą i nazwą zadania obok private-package.json oraz public-draft.json i obu archiwów. BWE wypisuje własną obserwację źródła w logu. Odczyt API i identyczność skrótów nadal wymagają osobnego sprawdzenia; raport publiczny nie jest dowodem publikacji.

## Prerelease 0.39.5-1
Walidacja źródeł dopuszcza numeryczny sufiks etapowy X.Y.Z-N z dodatnim N bez zera wiodącego. CI zachowuje wszystkie wymagane testy; wykorzystuje Ubuntu 24.04 i sprawdza istniejące narzędzia audio przed instalacją. Dłuższy, nadal ograniczony budżet zależności wynika z timeoutu run 47200264994. Wynik prerelease i wyniki stabilnego hosta pozostają odrębne.
