"""Pure, local skill scaffold planner: no writes, execution, or host privileges."""
import re
import unicodedata
from .skill_audit import audit_skill_library

SESSION_POLICY = "## CHAT-WORK-EXECUTION-V2\n\nRun in the current Chat or Work session. Observe the actual host independently of product metadata. If unknown, report UNKNOWN and use only confirmed direct capabilities. Never launch, switch to or delegate to another session. In Chat use authorized conversation tools. In Work also use available workspace files and local tests within scope. For repository operations use the GitHub connector, verify each write independently and reconcile uncertain outcomes before retry. Missing capabilities block only dependent work. Preserve authorization, acceptance gates, queue, checkpoint, original deadline and AUTO \u00d73 phase count. Historical handoff and worker procedures remain inactive. Do not claim background execution, native activation or parallel work without evidence. Distinguish READ_OK from SKILL_READ_FAILED. This policy overrides older single-mode instructions."

# Conservative scaffold preflight; not a natural-language semantic verifier.
_HOST_DEPENDENCY = re.compile(r"\b(?:Work|WORK|WORK_NATIVE|WORK_PENDING|HANDOFF_READY)\b|\b(?i:work\s+(?:mode|host|session)|computer\s+use|codex|separate\s+agent\s+session)\b")


_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z")
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
             *(f"lpt{i}" for i in range(1, 10))}


_IMPLICIT = {"true", "false", "null", "yes", "no", "on", "off", "y", "n"}


def _safe_inventory_path(path):
    if not isinstance(path, str):
        return False
    reserved = _RESERVED | {f"{prefix}{digit}" for prefix in ("com", "lpt")
                            for digit in "¹²³"}
    return all(
        part not in ("", ".", "..") and not part.endswith((".", " "))
        and not any(ch in '\\:<>"|?*' or ord(ch) < 32 or ord(ch) == 127
                    or 0xD800 <= ord(ch) <= 0xDFFF for ch in part)
        and part.split(".", 1)[0].rstrip(" ").casefold() not in reserved
        for part in path.split("/"))


def _validate_inventory(existing):
    if not isinstance(existing, dict) or any(
            not _safe_inventory_path(path) for path in existing):
        raise ValueError("Expected complete existing document inventory")
    prefixes, leaves = {}, set()
    for path in existing:
        parts = path.split("/")
        for n in range(1, len(parts) + 1):
            original = "/".join(parts[:n])
            key = _portable(original)
            if prefixes.setdefault(key, original) != original:
                raise ValueError("Ambiguous existing inventory path")
        leaves.add(_portable(path))
    for leaf in leaves:
        parts = leaf.split("/")
        if any("/".join(parts[:n]) in leaves for n in range(1, len(parts))):
            raise ValueError("Existing inventory member conflicts with a directory")


def _portable(path):
    return unicodedata.normalize("NFC", path).casefold()


def _scaffold_document(name, description, body, existing):
    """Return a new document mapping only; the caller must authorize and verify writes."""
    if (not isinstance(name, str) or not 1 <= len(name) <= 64
            or not _NAME.fullmatch(name) or name in _RESERVED or name in _IMPLICIT):
        raise ValueError("Invalid skill name")
    if (not isinstance(description, str) or not 1 <= len(description.strip()) <= 500
            or any(ord(c) < 32 or ord(c) == 127 for c in description)
            or any(c in description for c in (":", "#", "\\", "'", '"'))
            or description.strip()[0] in "-?[]{}&*!|>%@\x60"
            or not description.strip()[0].isalpha()
            or description.strip().casefold() in _IMPLICIT):
        raise ValueError("Description must be a safe plain frontmatter scalar")
    if not isinstance(body, str) or not body.strip():
        raise ValueError("A substantive body is required")
    if ("CHAT-WORK-EXECUTION-V2" in body or _HOST_DEPENDENCY.search(body)
            or _HOST_DEPENDENCY.search(description)):
        raise ValueError("New active skill instructions must support both Chat and Work without requiring a host switch")
    _validate_inventory(existing)
    prefix = f"skills/{name}/"
    if any(_portable(p).startswith(_portable(prefix)) or
           _portable(p) in {"skills", _portable(prefix[:-1])} for p in existing):
        raise ValueError("Skill directory already exists")
    path = prefix + "SKILL.md"
    content = f"---\nname: {name}\ndescription: {description.strip()}\n---\n\n{SESSION_POLICY}\n\n{body.strip()}\n"
    return {path: content}


def plan_skill(name, description, body, existing):
    """Plan and audit a standalone skill document."""
    result = _scaffold_document(name, description, body, existing)
    report = audit_skill_library(result)
    if report["findings"]:
        raise ValueError("New skill has static audit findings")
    return result

def plan_skill_package(name, description, body, existing):
    """Plan a complete Chat-only skill package without writing any files."""
    result = _scaffold_document(name, description, body, existing)
    prefix = f"skills/{name}/"
    root = prefix + "SKILL.md"
    result[root] += "\nExecution policy reference: references/chat-only-operation.md.\n"
    result[prefix + "references/chat-only-operation.md"] = SESSION_POLICY + "\n"
    result[prefix + "agents/openai.yaml"] = "policy:\n  allow_implicit_invocation: true\n"
    report = audit_skill_library(result)
    if report["findings"]:
        raise ValueError("New skill package has static audit findings")
    return result
