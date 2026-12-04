"""Read-only static inventory of supplied skill documents, not host discovery."""
import re
import json
import math
import posixpath
import unicodedata
from collections import deque

_ROOT = re.compile(r"skills/([a-z0-9][a-z0-9-]*)/SKILL\.md\Z")
_REF = re.compile(r"(?<![\w/.:\-])(?:(?:\./)?references/(?:[\w.-]+/)*)?[\w.-]+\.(?:md|json)(?![\w/-]|\.\w)")
_LINK = re.compile(r"\]\(\s*(?:<([^>\r\n]+)>|([^\s)]+))")
_EXTERNAL = re.compile(r"(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)[^\s<>()]+")
_DOCUMENT = re.compile(r"\.(?:md|json)$")


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("Nonfinite JSON constant")


def _finite_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("Nonfinite JSON number")
    return result


def _targets(text, path, base, docs, issue):
    """Recognize simple Markdown destinations and conservative prose references."""
    def resolve(ref, explicit):
        if ref.startswith(("#", "/", "//")) or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", ref):
            return None
        ref = ref.split("#", 1)[0].split("?", 1)[0]
        if not _DOCUMENT.search(ref):
            return None
        if explicit:
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), ref))
            if not target.startswith(base + "/"):
                issue("REFERENCE_OUTSIDE_SKILL", path, target)
                return None
        elif ref.removeprefix("./").startswith("references/"):
            target = posixpath.normpath(base + "/" + ref.removeprefix("./"))
            if not target.startswith(base + "/"):
                issue("REFERENCE_OUTSIDE_SKILL", path, target)
                return None
        else:
            local = posixpath.join(posixpath.dirname(path), ref)
            target = local if local in docs else base + "/references/" + ref
            if target not in docs:
                return None
        if target not in docs:
            issue("MISSING_REFERENCE", path, target)
            return None
        return target

    for match in _LINK.finditer(text):
        target = resolve(match.group(1) or match.group(2), True)
        if target is not None:
            yield target
    prose = _EXTERNAL.sub(" ", _LINK.sub(" ", text))
    for match in _REF.finditer(prose):
        target = resolve(match.group(), False)
        if target is not None:
            yield target


def audit_skill_library(files):
    """Audit explicit references and reachable known siblings in a full snapshot.

    This is a conservative text scan, not a YAML or Markdown parser. It does
    not fetch external links, execute instructions, or prove runtime coverage.
    Caller must supply the complete intended skill subtree as UTF-8 text.
    """
    if not isinstance(files, dict) or not files:
        raise ValueError("Expected a nonempty document mapping")
    for path, content in files.items():
        if (not isinstance(path, str) or not isinstance(content, str)
                or any(p in ("", ".", "..") for p in path.split("/"))
                or "\\" in path or any(ord(c) < 32 or ord(c) == 127 for c in path)):
            raise ValueError("Invalid document path or content")
    docs = {p: v for p, v in files.items()
            if p.startswith("skills/") and p.endswith((".md", ".json"))}
    roots = sorted(p for p in docs if _ROOT.fullmatch(p))
    findings = []

    def issue(code, path, target=None):
        row = {"code": code, "path": path}
        if target is not None:
            row["target"] = target
        if row not in findings:
            findings.append(row)

    # Compare every path prefix: distinct files in case-equivalent
    # directories can collide even when their full filenames differ.
    portable = {}
    for path in sorted(docs):
        parts = path.split("/")
        for n in range(1, len(parts) + 1):
            prefix = "/".join(parts[:n])
            key = unicodedata.normalize("NFC", prefix).casefold()
            prior = portable.setdefault(key, prefix)
            if prior != prefix:
                issue("PORTABLE_PATH_COLLISION", prefix, prior)

    for p, content in docs.items():
        if not content.strip():
            issue("EMPTY_DOCUMENT", p)
        elif p.endswith(".json"):
            try:
                json.loads(content, object_pairs_hook=_unique_pairs,
                           parse_constant=_reject_constant, parse_float=_finite_float)
            except ValueError:
                issue("INVALID_JSON", p)
    # A directory can contain documents yet have no valid skill entry point.
    root_dirs = {root.rsplit("/", 1)[0] for root in roots}
    document_dirs = {"/".join(path.split("/")[:2]) for path in docs
                     if len(path.split("/")) >= 3}
    for directory in sorted(document_dirs - root_dirs):
        issue("MISSING_SKILL_ROOT", directory, directory + "/SKILL.md")
    reached = set()
    for root in roots:
        base = root.rsplit("/", 1)[0]
        expected = _ROOT.fullmatch(root).group(1)
        content = docs[root]
        header = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", content, re.S)
        if not header:
            issue("MISSING_FRONTMATTER", root)
        else:
            fields = header.group(1).replace("\r\n", "\n")
            # Count every top-level declaration, including malformed values.
            # This is intentionally a plain-key scan, not a YAML parser.
            names = re.findall(r"^name:[ \t]*(.*)$", fields, re.M)
            # Count simple YAML aliases too, while requiring the canonical
            # plain declaration for our package format. Do not count comments
            # or nested keys. This remains a conservative scan, not YAML parsing.
            name_keys = re.findall(r"""^(?:name|"name"|'name')[ \t]*:""", fields, re.M)
            if len(name_keys) != 1 or [name.strip() for name in names] != [expected]:
                issue("SKILL_IDENTITY_MISMATCH", root)
            descriptions = re.findall(r"^description:[ \t]*(.*)$", fields, re.M)
            description_keys = re.findall(r"""^(?:description|"description"|'description')[ \t]*:""", fields, re.M)
            if len(description_keys) > 1:
                issue("AMBIGUOUS_DESCRIPTION", root)
            elif not descriptions or not descriptions[0].strip():
                issue("MISSING_DESCRIPTION", root)
        queue = deque([root])
        visited = set()
        while queue:
            path = queue.popleft()
            if path in visited:
                continue
            visited.add(path)
            reached.add(path)
            if not path.endswith(".md"):
                continue
            queue.extend(_targets(docs[path], path, base, docs, issue))
    for path in sorted(docs):
        if "/references/" in path and path not in reached:
            issue("UNREACHABLE_REFERENCE", path)
    if not roots:
        issue("NO_SKILL_ROOT", "skills")
    return {"skills": len(roots), "documents": len(docs), "reachable": len(reached),
            "findings": sorted(findings, key=lambda x: (x["path"], x["code"], x.get("target", "")))}
