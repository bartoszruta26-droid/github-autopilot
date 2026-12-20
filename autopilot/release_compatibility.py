"""Read-only release compatibility check against a pinned Git base.

Never execute candidate code. Run this module from the reviewed base when
available. This is a CI diagnostic; GitHub rules must separately require it.
"""
import argparse
import json
import math
import re
import subprocess
import sys

FLOOR = "868e282b6cec1cafb9d460a6f305cbfe05e90719"
PREFIXES = ("chatgpt-plugin/", "autopilot/", "tests/", ".github/workflows/")
REGULAR = {"100644", "100755"}
MANIFEST = "chatgpt-plugin/plugin.json"
COMPAT = "chatgpt-plugin/.codex-plugin/plugin.json"
CONTRACT = "chatgpt-plugin/skills/github-batch-operator/references/host-execution-contract.md"
PROFILE = "chatgpt-plugin/skills/github-batch-operator/references/default-profile.md"
SKILL = "chatgpt-plugin/skills/github-batch-operator/SKILL.md"
STARTUP_REFERENCE = "chatgpt-plugin/skills/github-batch-operator/references/manifest-startup-profile.md"
STARTUP_HEADER = "# STARTUP-PROFILE-ARCHIVE-V1\n\n"
STARTER = "Uruchom AutoPilot według profilu domyślnego."
ROOT_FILES = {"AGENTS.md", "BOOTSTRAP.md", "CUSTOM_INSTRUCTIONS.md",
              "README.md", "RELEASE_NOTES.md"}
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([1-9][0-9]*(?:\.(?:0|[1-9][0-9]*))*))?")
SHA = re.compile(r"[a-f0-9]{40}")
PROMPT_TERMS = ("w pierwszym przebiegu", "4 kolejne wersje", "12 prac",
                "12 zadań", "8 merytorycznych commitów", "180 sekund",
                "32 minut", "po każdym commicie verbose")
COMPACT_STARTERS = (STARTER, "Uruchom AUTO ×3 w podanym repozytorium.")
CURRENT_PROFILE_TERMS = ("45 minut", "480 sekund", "do 12 w kolejnych", "REPEAT-UNTIL-DEADLINE-V2")
SINGLE_PROFILE_TERMS = ("jedna aktywna wersja", "12 merytorycznych commitów na zadanie", "SINGLE-VERSION-V1", "COMMIT-12-V1")
CURRENT_CONTRACT_TERMS = ("DEFAULT-TIME-45-V2", "COMMIT-480-V1", "REPEAT-UNTIL-DEADLINE-V2", "45 min", "480 s")
CONTRACT_TERMS = ("HOST-EXECUTION-CONTRACT-V6", "DEFAULT-PROFILE-V2",
                  "CLOCK-PREFIX-V2", "TIME_UNKNOWN", "VERBOSE 4", "DEBUG 4",
                  "32 min", "35 min", "180 s", "40 odczytów")


def _version(value):
    m = VERSION.fullmatch(value) if isinstance(value, str) else None
    if not m:
        raise ValueError("Invalid package version")
    return (*map(int, m.groups()[:3]), m[4] is None,
            tuple(map(int, m[4].split("."))) if m[4] is not None else ())


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate manifest key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("Non-finite manifest number")


def _finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("Non-finite manifest number")
    return parsed


def _manifest(read, rev, path):
    return json.loads(read(rev, path), object_pairs_hook=_pairs,
                      parse_constant=_reject_constant, parse_float=_finite_float)


def _interface(m):
    return m["extensions"]["com.openai"]["interface"] if "extensions" in m else m["interface"]


def evaluate(base_tree, head_tree, read, base, head):
    """Tree maps contain literal path -> (mode, blob SHA); read is scoped."""
    issues = []
    protected = {p for p, (mode, _) in base_tree.items()
                 if mode in REGULAR and (p.startswith(PREFIXES) or p in ROOT_FILES)}
    for path in sorted(protected):
        if path not in head_tree or head_tree[path][0] not in REGULAR:
            issues.append("REMOVED_OR_NONREGULAR:" + path)
    for path in (MANIFEST, COMPAT, CONTRACT, PROFILE, SKILL):
        if path not in head_tree or head_tree[path][0] not in REGULAR:
            issues.append("REQUIRED_PATH:" + path)
    if issues:
        return issues
    try:
        prior = _manifest(read, base, MANIFEST)
        a = _manifest(read, head, MANIFEST)
        b = _manifest(read, head, COMPAT)
        if a["name"] != prior["name"] or b["name"] != a["name"]:
            issues.append("PLUGIN_IDENTITY_CHANGED")
        if _version(a["version"]) < _version(prior["version"]):
            issues.append("PACKAGE_VERSION_DOWNGRADE")
        if a["version"] != b["version"]:
            issues.append("MANIFEST_VERSION_MISMATCH")
        ia, ib = _interface(a), _interface(b)
        pa, pb = ia["defaultPrompt"], ib["defaultPrompt"]
        prior_prompts = _interface(prior)["defaultPrompt"]
        if (not isinstance(prior_prompts, list) or not prior_prompts
                or any(not isinstance(p, str) or not p.strip() for p in prior_prompts)):
            issues.append("INVALID_BASE_STARTUP_METADATA")
            return issues
        prior_prompt = prior_prompts[0]
        if (not isinstance(pa, list) or not pa or pa != pb
                or any(not isinstance(p, str) or not p.strip() for p in pa)):
            issues.append("DEFAULT_PROMPT_MISMATCH")
            return issues
        texts = {p: read(head, p) for p in (CONTRACT, PROFILE, SKILL)}
        profile_text = pa[0]
        prior_profile = prior_prompt
        if prior_prompt in COMPACT_STARTERS:
            prior_profile = read(base, STARTUP_REFERENCE)
            if pa[0] not in COMPACT_STARTERS:
                issues.append("STARTUP_METADATA_REGRESSION")
        if pa[0] == COMPACT_STARTERS[1] and "references/auto-x3.md" not in texts[SKILL]:
            issues.append("MISSING_AUTO_X3_PROFILE")
        if pa[0] in COMPACT_STARTERS:
            if (json.dumps(ia, sort_keys=True) != json.dumps(ib, sort_keys=True)
                    or not 1 <= len(pa) <= 3 or len(set(pa)) != len(pa)
                    or any(len(p) > 128 or "@" in p or p.splitlines() != [p]
                           or any(ord(ch) < 32 or ord(ch) == 127 for ch in p)
                           for p in pa)
                    or not isinstance(ia.get("longDescription"), str)
                    or not 1 <= len(ia["longDescription"].strip()) <= 4000
                    or len(ia["longDescription"]) > 4000):
                issues.append("INVALID_STARTUP_METADATA")
            if (head_tree.get(STARTUP_REFERENCE, (None,))[0] not in REGULAR
                    or "references/manifest-startup-profile.md" not in texts[SKILL]):
                issues.append("MISSING_STARTUP_PROFILE")
                return issues
            profile_text = read(head, STARTUP_REFERENCE)
            expected = prior_profile if prior_prompt in COMPACT_STARTERS else STARTUP_HEADER + prior_prompt + "\n"
            if profile_text != expected:
                issues.append("STARTUP_PROFILE_CONTENT_CHANGED")
        if any(term not in profile_text.casefold() for term in PROMPT_TERMS):
            issues.append("DEFAULT_PROFILE_REGRESSION")
        combined = "\n".join(texts.values())
        if any(term.casefold() not in combined.casefold() for term in CONTRACT_TERMS):
            issues.append("HOST_CONTRACT_REGRESSION")
        if "DEFAULT-TIME-45-V2" in prior_profile or "DEFAULT-TIME-45-V2" in profile_text:
            if any(term.casefold() not in profile_text.casefold() for term in CURRENT_PROFILE_TERMS):
                issues.append("CURRENT_PROFILE_REGRESSION")
            if any(term not in texts[CONTRACT] for term in CURRENT_CONTRACT_TERMS):
                issues.append("CURRENT_CONTRACT_REGRESSION")
        if "SINGLE-VERSION-V1" in prior_profile or "SINGLE-VERSION-V1" in profile_text:
            if any(term.casefold() not in profile_text.casefold() for term in SINGLE_PROFILE_TERMS):
                issues.append("SINGLE_VERSION_PROFILE_REGRESSION")
            if any(marker not in texts[CONTRACT] for marker in ("SINGLE-VERSION-V1", "COMMIT-12-V1")):
                issues.append("SINGLE_VERSION_CONTRACT_REGRESSION")
        for path in (PROFILE, SKILL):
            if "DEFAULT-PROFILE-V2" not in texts[path] or "po każdym commicie" not in texts[path].casefold():
                issues.append("PER_COMMIT_PROFILE_REGRESSION:" + path)
        if "HOST-EXECUTION-CONTRACT-V6" not in texts[CONTRACT]:
            issues.append("CANONICAL_CONTRACT_REGRESSION")
        prior_contract = read(base, CONTRACT)
        if any(marker in prior_contract and marker not in texts[CONTRACT]
               for marker in ("COMMAND-REENTRY-V1", "--repeat-until-deadline")):
            issues.append("COMMAND_REENTRY_REGRESSION")
    except (ValueError, KeyError, TypeError, UnicodeError) as exc:
        issues.append("INVALID_RELEASE_METADATA:" + type(exc).__name__)
    return issues


def git(*args):
    return subprocess.run(["git", *args], check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=60).stdout


def git_tree(rev):
    raw = git("ls-tree", "-r", "-z", rev)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Tree inventory exceeds bound")
    result = {}
    for row in raw.split(b"\0"):
        if not row:
            continue
        meta, path = row.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        name = path.decode("utf-8")
        if name in result:
            raise ValueError("Duplicate tree path")
        result[name] = (mode, oid)
    return result


def read_blob(rev, path):
    spec = rev + ":" + path
    if int(git("cat-file", "-s", spec)) > 1024 * 1024:
        raise ValueError("Release metadata exceeds bound")
    return git("cat-file", "blob", spec).decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    base, head = args.base, args.head
    if not SHA.fullmatch(base) or not SHA.fullmatch(head):
        parser.error("Use full observed commit SHAs")
    for ancestor, descendant in ((FLOOR, base), (base, head)):
        result = subprocess.run(["git", "merge-base", "--is-ancestor", ancestor, descendant],
                                capture_output=True, timeout=60)
        if result.returncode:
            print("RECONCILE_REQUIRED: candidate must descend from current reviewed base and release floor")
            return 1
    issues = evaluate(git_tree(base), git_tree(head), read_blob, base, head)
    print(json.dumps({"baseSha": base, "headSha": head,
                      "releaseFloor": FLOOR, "issues": issues}, ensure_ascii=True))
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
