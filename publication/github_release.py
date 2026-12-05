"""Evidence-bound GitHub prerelease publisher for this repository.

The only live caller is the explicitly authorized release-request workflow.
No execution of source artifacts; no stable releases or overwrite/delete.
"""
import argparse
import hashlib
import io
import json
import re
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path
from publication.prepare_private import _manifest, _manifest_pair, _validate_portable_inventory

REPO = "bartoszruta26-droid/github-autopilot"
REQUEST_PATH = ".autopilot-release/request.json"
WORKFLOW = ".github/workflows/autopilot.yml"
MAX_ARTIFACT = 32 * 1024 * 1024
MAX_PACKAGE = 8 * 1024 * 1024
MAX_UNPACKED = 32 * 1024 * 1024
REQUIRED_JOBS = {"verify", "bwe-cpu"}
FIELDS = {"schemaVersion", "repository", "version", "sourceSha", "sourceTree",
          "runId", "runAttempt", "artifactId", "artifactSha256", "zipSha256",
          "publicDistributionAuthorized"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _exact_int(value, expected):
    # Python equates True with 1 and 10.0 with 10; evidence does not.
    return type(value) is int and value == expected


def validate_request(r):
    require(isinstance(r, dict) and set(r) == FIELDS, "Invalid release request")
    require(type(r["schemaVersion"]) is int and r["schemaVersion"] == 1
            and r["repository"] == REPO, "Invalid request identity")
    require(r["publicDistributionAuthorized"] is True, "Explicit distribution authorization required")
    require(isinstance(r["version"], str) and len(r["version"]) <= 64
            and re.fullmatch(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)-[1-9][0-9]*", r["version"]),
            "Only numeric prereleases supported")
    for k in ("sourceSha", "sourceTree"):
        require(isinstance(r[k], str) and re.fullmatch(r"[a-f0-9]{40}", r[k])
                and r[k] != "0" * 40, "Expected full, non-null source SHA")
    for k in ("artifactSha256", "zipSha256"):
        require(isinstance(r[k], str) and re.fullmatch(r"[a-f0-9]{64}", r[k]), "Expected SHA-256")
    for k in ("runId", "runAttempt", "artifactId"):
        require(type(r[k]) is int and r[k] > 0, "Invalid evidence ID")
    return "v" + r["version"]


def validate_ci(r, run, jobs, artifact):
    validate_request(r)
    require(isinstance(run, dict) and isinstance(run.get("repository"), dict)
            and isinstance(run.get("head_repository"), dict),
            "Malformed CI run metadata")
    require(_exact_int(run.get("id"), r["runId"])
            and _exact_int(run.get("run_attempt"), r["runAttempt"])
            and run.get("head_sha") == r["sourceSha"] and run.get("head_branch") == "main"
            and run.get("event") == "push" and run.get("path") == WORKFLOW
            and run.get("status") == "completed" and run.get("conclusion") == "success"
            and run.get("repository", {}).get("full_name") == REPO
            and run.get("head_repository", {}).get("full_name") == REPO,
            "CI not exact successful main push")
    require(isinstance(jobs, list) and len(jobs) == len(REQUIRED_JOBS)
            and all(isinstance(j, dict) and isinstance(j.get("name"), str)
                    and type(j.get("id")) is int for j in jobs)
            and {j["name"] for j in jobs} == REQUIRED_JOBS
            and len({j["id"] for j in jobs}) == len(REQUIRED_JOBS), "Missing or ambiguous CI jobs")
    for j in jobs:
        require(type(j.get("id")) is int and j["id"] > 0 and _exact_int(j.get("run_id"), r["runId"])
                and _exact_int(j.get("run_attempt"), r["runAttempt"]) and j.get("head_sha") == r["sourceSha"]
                and j.get("status") == "completed" and j.get("conclusion") == "success",
                "CI job not exact successful attempt")
    require(isinstance(artifact, dict) and isinstance(artifact.get("workflow_run"), dict),
            "Malformed artifact metadata")
    w = artifact["workflow_run"]
    require(_exact_int(artifact.get("id"), r["artifactId"]) and artifact.get("expired") is False
            and artifact.get("name") == "autopilot-report-" + str(r["runId"])
            and artifact.get("digest") == "sha256:" + r["artifactSha256"]
            and _exact_int(w.get("id"), r["runId"]) and w.get("head_sha") == r["sourceSha"]
            and w.get("head_branch") == "main"
            and type(artifact.get("size_in_bytes")) is int
            and 0 < artifact["size_in_bytes"] <= MAX_ARTIFACT, "Artifact evidence mismatch")


def _entries(z, maximum):
    entries = z.infolist()
    require(len(entries) <= 1024 and sum(x.file_size for x in entries) <= maximum,
            "Archive expansion limit")
    names = [x.filename for x in entries]
    require(len(names) == len(set(names)), "Duplicate ZIP members")
    for x in entries:
        require(not x.is_dir() and not x.flag_bits & 1
                and stat.S_IFMT(x.external_attr >> 16) in (0, stat.S_IFREG),
                "Unexpected nonregular or encrypted archive member")
    _validate_portable_inventory(names)
    return set(names)


def verify_package(r, outer):
    """Return original exact package bytes; never extract to filesystem."""
    validate_request(r)
    require(isinstance(outer, bytes) and 0 < len(outer) <= MAX_ARTIFACT
            and sha256(outer) == r["artifactSha256"], "Outer artifact digest mismatch")
    with zipfile.ZipFile(io.BytesIO(outer)) as z:
        names = _entries(z, MAX_UNPACKED)
        needed = {"source-provenance.json", "private-package.json", "github-autopilot-private.zip"}
        require(needed <= names, "Missing package evidence")
        require(z.getinfo("github-autopilot-private.zip").file_size <= MAX_PACKAGE, "Package too large")
        provenance = _manifest(z.read("source-provenance.json"))
        receipt = _manifest(z.read("private-package.json"))
        package = z.read("github-autopilot-private.zip")
    require(provenance.get("headSha") == r["sourceSha"] and provenance.get("treeSha") == r["sourceTree"]
            and _exact_int(provenance.get("runId"), r["runId"])
            and _exact_int(provenance.get("runAttempt"), r["runAttempt"])
            and provenance.get("job") == "verify", "Checkout provenance mismatch")
    require(receipt.get("status") == "PACKAGE_VERIFIED" and receipt.get("version") == r["version"]
            and receipt.get("sha256") == r["zipSha256"] == sha256(package), "Package receipt mismatch")
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        names = _entries(z, MAX_UNPACKED)
        hashes = receipt.get("fileSha256")
        require(isinstance(hashes, dict) and set(hashes) == names and _exact_int(receipt.get("files"), len(names)),
                "Package inventory mismatch")
        require(all(n in ("plugin.json", ".codex-plugin/plugin.json") or n.startswith(("skills/", "assets/"))
                    for n in names), "Unexpected package path")
        files = {n: z.read(n) for n in names}
        require(all(sha256(data) == hashes[n] for n, data in files.items()), "Package member digest mismatch")
        manifest, _ = _manifest_pair(files)
        require(manifest["name"] == "github-autopilot" and manifest["version"] == r["version"],
                "Package manifest mismatch")
    return package


def release_files(r, package):
    require(sha256(package) == r["zipSha256"], "Package bytes changed")
    name = "github-autopilot-" + r["version"] + ".zip"
    return {name: package, "SHA256SUMS.txt": (r["zipSha256"] + "  " + name + "\n").encode("ascii")}


def check_release(r, release, files, *, draft):
    require(isinstance(release, dict), "Malformed release metadata")
    require(release.get("tag_name") == validate_request(r) and release.get("prerelease") is True
            and release.get("draft") is draft and release.get("target_commitish") == r["sourceSha"]
            and type(release.get("id")) is int and release["id"] > 0, "Release identity mismatch")
    assets = release.get("assets")
    require(isinstance(assets, list) and len(assets) == len(files)
            and all(isinstance(a, dict) and isinstance(a.get("name"), str)
                    and type(a.get("id")) is int for a in assets)
            and {a["name"] for a in assets} == set(files)
            and len({a["id"] for a in assets}) == len(files), "Release asset inventory mismatch")
    for a in assets:
        data = files[a["name"]]
        require(type(a.get("id")) is int and a["id"] > 0 and a.get("state") == "uploaded"
                and _exact_int(a.get("size"), len(data)) and a.get("digest") == "sha256:" + sha256(data),
                "Release asset metadata mismatch")


def gh(*args):
    return subprocess.run(["gh", *args], check=True, stdout=subprocess.PIPE,
                          timeout=90).stdout


def api(path):
    return _manifest(gh("api", "repos/" + REPO + "/" + path))


def api_pages(path):
    pages = _manifest(gh("api", "--paginate", "--slurp", "repos/" + REPO + "/" + path))
    require(isinstance(pages, list) and bool(pages)
            and all(isinstance(page, list) for page in pages),
            "Malformed paginated inventory")
    return [item for page in pages for item in page]


def _is_object_sha(value):
    return isinstance(value, str) and value != "0" * 40 and re.fullmatch(r"[a-f0-9]{40}", value) is not None


def main_head(r):
    ref = api("git/ref/heads/main")
    require(isinstance(ref, dict) and ref.get("ref") == "refs/heads/main"
            and isinstance(ref.get("object"), dict) and ref["object"].get("type") == "commit"
            and _is_object_sha(ref["object"].get("sha")), "Malformed main ref metadata")
    require(ref["object"]["sha"] == r["sourceSha"], "main changed")

    commit = api("git/commits/" + r["sourceSha"])
    require(isinstance(commit, dict) and _is_object_sha(commit.get("sha"))
            and isinstance(commit.get("tree"), dict) and _is_object_sha(commit["tree"].get("sha")),
            "Malformed source commit metadata")
    require(commit["sha"] == r["sourceSha"], "Source commit mismatch")
    require(commit["tree"]["sha"] == r["sourceTree"], "Source tree mismatch")


def release_matches(tag):
    releases = api_pages("releases?per_page=100")
    require(all(isinstance(row, dict) and isinstance(row.get("tag_name"), str)
                and bool(row["tag_name"]) for row in releases), "Malformed release inventory")
    return [row for row in releases if row["tag_name"] == tag]


def tag_matches(tag):
    refs = api("git/matching-refs/tags/" + tag)
    require(isinstance(refs, list)
            and all(isinstance(row, dict) and isinstance(row.get("ref"), str)
                    and row["ref"].startswith("refs/tags/") for row in refs),
            "Malformed tag inventory")
    selected = [row for row in refs if row["ref"] == "refs/tags/" + tag]
    for row in selected:
        obj = row.get("object")
        require(isinstance(obj, dict) and isinstance(obj.get("sha"), str)
                and re.fullmatch(r"[a-f0-9]{40}", obj["sha"]) is not None,
                "Malformed tag identity")
    return selected


def readback(r, release, files, *, draft):
    check_release(r, release, files, draft=draft)
    for a in release["assets"]:
        data = gh("api", "-H", "Accept: application/octet-stream",
                  "repos/" + REPO + "/releases/assets/" + str(a["id"]))
        require(data == files[a["name"]], "Remote asset bytes mismatch")


def publish(r):
    tag = validate_request(r)
    main_head(r)
    run = api("actions/runs/" + str(r["runId"]))
    jobs = api("actions/runs/" + str(r["runId"]) + "/attempts/" + str(r["runAttempt"]) + "/jobs?per_page=100")
    require(isinstance(jobs, dict) and _exact_int(jobs.get("total_count"), len(REQUIRED_JOBS))
            and isinstance(jobs.get("jobs"), list), "Unexpected CI job count or inventory")
    artifact = api("actions/artifacts/" + str(r["artifactId"]))
    validate_ci(r, run, jobs["jobs"], artifact)
    outer = gh("api", "repos/" + REPO + "/actions/artifacts/" + str(r["artifactId"]) + "/zip")
    package = verify_package(r, outer)
    files = release_files(r, package)
    existing, refs = release_matches(tag), tag_matches(tag)
    if existing:
        require(len(existing) == 1 and existing[0].get("draft") is False
                and len(refs) == 1 and refs[0]["object"]["sha"] == r["sourceSha"],
                "Existing release/draft conflict: reconcile, never overwrite")
        readback(r, existing[0], files, draft=False)
        return {"status": "ALREADY_VERIFIED", "tag": tag, "releaseId": existing[0]["id"]}
    require(not refs, "Existing tag conflict: reconcile, never overwrite")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for name, data in files.items():
            (root / name).write_bytes(data)
        notes = root / "notes.md"
        notes.write_text("GitHub AutoPilot " + r["version"] + " — prerelease.\n\n"
                         "Exact source: " + r["sourceSha"] + "\n"
                         "CI run: " + str(r["runId"]) + "\n"
                         "Package SHA-256: " + r["zipSha256"] + "\n\n"
                         "Not a stable release; real host evaluation remains separate.\n", encoding="utf-8")
        main_head(r)
        require(not release_matches(tag) and not tag_matches(tag), "Release/tag appeared before creation")
        gh("release", "create", tag, *(str(root / name) for name in files), "--repo", REPO,
           "--target", r["sourceSha"], "--draft", "--prerelease", "--latest=false",
           "--title", "GitHub AutoPilot " + r["version"], "--notes-file", str(notes))
        drafts = release_matches(tag)
        require(len(drafts) == 1, "Draft creation not reconciled")
        draft = drafts[0]
        readback(r, draft, files, draft=True)
        main_head(r)
        fresh = release_matches(tag)
        require(len(fresh) == 1 and fresh[0]["id"] == draft["id"], "Draft changed")
        check_release(r, fresh[0], files, draft=True)
        verified_assets = {asset["name"]: asset["id"] for asset in draft["assets"]}
        current_assets = {asset["name"]: asset["id"] for asset in fresh[0]["assets"]}
        require(current_assets == verified_assets,
                "Draft assets changed since byte-for-byte verification")
        refs = tag_matches(tag)
        require(not refs or (len(refs) == 1 and refs[0]["object"]["sha"] == r["sourceSha"]),
                "Tag conflict before publication")
        # No retry of an ambiguous mutation. A stopped draft is for reconciliation.
        gh("api", "--method", "PATCH", "repos/" + REPO + "/releases/" + str(draft["id"]),
           "-F", "draft=false", "-F", "prerelease=true", "-f", "make_latest=false")
    published = release_matches(tag)
    refs = tag_matches(tag)
    require(len(published) == 1 and published[0]["id"] == draft["id"] and len(refs) == 1
            and refs[0]["object"]["sha"] == r["sourceSha"], "Published release/tag mismatch")
    readback(r, published[0], files, draft=False)
    return {"status": "RELEASE_READBACK_VERIFIED", "tag": tag, "releaseId": draft["id"],
            "sha256": r["zipSha256"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--publish", action="store_true")
    a = parser.parse_args()
    require(a.publish, "Explicit publication mode required")
    r = _manifest(Path(a.request).read_bytes())
    print(json.dumps(publish(r), sort_keys=True))


if __name__ == "__main__":
    main()
