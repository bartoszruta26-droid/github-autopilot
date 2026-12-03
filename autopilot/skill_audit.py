"""Read-only static inventory of supplied skill documents, not host discovery."""
import re
from collections import deque

_ROOT = re.compile(r"skills/([a-z0-9][a-z0-9-]*)/SKILL\.md\Z")
_REF = re.compile(r"(?<![\w/.:\-])(?:(?:\./)?references/)?[\w.-]+\.(?:md|json)(?![\w/-]|\.\w)")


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
                or "\\" in path or any(ord(c) < 32 for c in path)):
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

    for p, content in docs.items():
        if not content.strip():
            issue("EMPTY_DOCUMENT", p)
    reached = set()
    for root in roots:
        base = root.rsplit("/", 1)[0]
        expected = _ROOT.fullmatch(root).group(1)
        content = docs[root]
        header = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", content, re.S)
        if not header:
            issue("MISSING_FRONTMATTER", root)
        else:
            names = re.findall(r"^name:[ \t]*([a-z0-9-]+)[ \t]*$", header.group(1), re.M)
            if names != [expected]:
                issue("SKILL_IDENTITY_MISMATCH", root)
            if not re.search(r"^description:[ \t]*\S", header.group(1), re.M):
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
            for match in _REF.finditer(docs[path]):
                ref = match.group().removeprefix("./")
                if ref.startswith("references/"):
                    target = base + "/" + ref
                    if target not in docs:
                        issue("MISSING_REFERENCE", path, target)
                        continue
                else:
                    target = base + "/references/" + ref
                    if target not in docs:
                        continue
                queue.append(target)
    for path in sorted(docs):
        if "/references/" in path and path not in reached:
            issue("UNREACHABLE_REFERENCE", path)
    if not roots:
        issue("NO_SKILL_ROOT", "skills")
    return {"skills": len(roots), "documents": len(docs), "reachable": len(reached),
            "findings": sorted(findings, key=lambda x: (x["path"], x["code"], x.get("target", "")))}
