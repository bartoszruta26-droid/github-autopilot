"""Pure, local skill scaffold planner: no writes, execution, or host privileges."""
import re
from .skill_audit import audit_skill_library

_NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*\Z")
_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
             *(f"lpt{i}" for i in range(1, 10))}


def plan_skill(name, description, body, existing):
    """Return a new document mapping only; the caller must authorize and verify writes."""
    if (not isinstance(name, str) or not 1 <= len(name) <= 64
            or not _NAME.fullmatch(name) or name in _RESERVED):
        raise ValueError("Invalid skill name")
    if (not isinstance(description, str) or not 1 <= len(description.strip()) <= 500
            or any(ord(c) < 32 or ord(c) == 127 for c in description)
            or any(c in description for c in (":", "#", "\\", "'", '"'))
            or description.strip()[0] in "-?[]{}&*!|>%@\x60"):
        raise ValueError("Description must be a safe plain frontmatter scalar")
    if not isinstance(body, str) or not body.strip():
        raise ValueError("A substantive body is required")
    if not isinstance(existing, dict) or any(not isinstance(p, str) for p in existing):
        raise ValueError("Expected complete existing document inventory")
    prefix = f"skills/{name}/"
    if any(p.casefold().startswith(prefix.casefold()) or
           p.casefold() == prefix[:-1].casefold() for p in existing):
        raise ValueError("Skill directory already exists")
    path = prefix + "SKILL.md"
    content = f"---\nname: {name}\ndescription: {description.strip()}\n---\n\n{body.strip()}\n"
    report = audit_skill_library({path: content})
    if report["findings"]:
        raise ValueError("New skill has static audit findings")
    return {path: content}
