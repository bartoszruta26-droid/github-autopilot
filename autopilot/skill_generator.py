"""Pure, local skill scaffold planner: no writes, execution, or host privileges."""
import re
import unicodedata
from .skill_audit import audit_skill_library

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


def plan_skill(name, description, body, existing):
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
    _validate_inventory(existing)
    prefix = f"skills/{name}/"
    if any(_portable(p).startswith(_portable(prefix)) or
           _portable(p) in {"skills", _portable(prefix[:-1])} for p in existing):
        raise ValueError("Skill directory already exists")
    path = prefix + "SKILL.md"
    content = f"---\nname: {name}\ndescription: {description.strip()}\n---\n\n{body.strip()}\n"
    report = audit_skill_library({path: content})
    if report["findings"]:
        raise ValueError("New skill has static audit findings")
    return {path: content}
