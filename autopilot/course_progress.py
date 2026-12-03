"""Evidence-bound chapter status and quality gates; no content generation.

A trusted reviewer supplies measurements and gate receipts for the exact
observed commit. Counts do not establish factual or pedagogical quality.
"""
from autopilot.run_reporting import _label, _sha

COUNTS = ("characters", "sections", "tables", "diagrams", "cases", "questions",
          "sources", "media")
GATES = ("content", "sources", "media", "gift", "structure", "moodleImport")
_FIELDS = {"chapterId", "commit", "observedHead", "measurements", "gates"}


def review_chapter(record, standard, *, authorized):
    """Return separate quantitative and qualitative results, unknown stays unknown.

    Standard is an explicit trusted course-specific minimum, not a default.
    Import is required for READY; no claim that an import was actually performed.
    """
    if authorized is not True:
        raise PermissionError("Chapter review not authorized")
    if not isinstance(record, dict) or set(record) != _FIELDS:
        raise ValueError("Invalid chapter record")
    if not _label(record["chapterId"]) or not _sha(record["commit"]) or record["commit"] != record["observedHead"]:
        raise ValueError("Fresh exact commit observation required")
    if not isinstance(standard, dict) or set(standard) != set(COUNTS) or any(
            type(v) is not int or v < 0 for v in standard.values()):
        raise ValueError("Explicit course standard required")
    m, gates = record["measurements"], record["gates"]
    if not isinstance(m,dict) or set(m)!=set(COUNTS) or any(
            v is not None and (type(v) is not int or v < 0) for v in m.values()):
        raise ValueError("Invalid chapter measurement")
    if not isinstance(gates,dict) or set(gates)!=set(GATES):
        raise ValueError("Explicit gate observations required")
    statuses = {}
    for k,g in gates.items():
        if g is None:
            statuses[k]="NOT_RUN";continue
        if (not isinstance(g,dict) or set(g)!={"status","commit","ref"}
                or g["status"] not in ("PASS","FAIL") or g["commit"]!=record["commit"]
                or not _label(g["ref"])):
            raise ValueError("Stale or malformed gate evidence")
        statuses[k]=g["status"]
    measures = {k:dict(actual=m[k],minimum=standard[k],
                       status="UNKNOWN" if m[k] is None else "PASS" if m[k]>=standard[k] else "BELOW")
                for k in COUNTS}
    numeric_ok = all(v["status"]=="PASS" for v in measures.values())
    editorial_ok = all(statuses[k]=="PASS" for k in GATES if k!="moodleImport")
    state = ("READY" if numeric_ok and editorial_ok and statuses["moodleImport"]=="PASS"
             else "IMPORT_UNCONFIRMED" if numeric_ok and editorial_ok and statuses["moodleImport"]=="NOT_RUN"
             else "REVIEW_REQUIRED")
    return dict(state=state, measurements=measures,gates=statuses,
                numericalStandardMet=numeric_ok,editorialGatesMet=editorial_ok,
                importConfirmed=statuses["moodleImport"]=="PASS")
