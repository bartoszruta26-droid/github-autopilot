"""Linux standalone executor for trusted local plans. Run with python3 -m autopilot.auto_x3 PLAN STATE."""
import concurrent.futures as futures
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

PHASES = ("repair", "develop", "optimize")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def command(argv, timeout):
    start = time.monotonic()
    with subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL) as proc:
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            code = 124
    return code, round(time.monotonic() - start, 3)


def validate(tasks):
    seen = {}
    for task in tasks:
        key, phase = task["id"], PHASES.index(task["phase"])
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError("invalid or duplicate id")
        if any(dep not in seen or seen[dep] > phase for dep in task.get("needs", [])):
            raise ValueError("dependencies must precede task")
        seen[key] = phase
        for argv in [task["run"]] + ([task["verify"]] if "verify" in task else []):
            if not isinstance(argv, list) or not argv or not all(isinstance(s, str) for s in argv):
                raise ValueError("expected argv")
        for field in ("resources", "audit_inputs"):
            items = task.get(field, [])
            if not isinstance(items, list) or not all(isinstance(x, str) and x for x in items):
                raise ValueError(field)
        if task.get("audit_inputs") and not task.get("readonly"):
            raise ValueError("only read-only audits can be cached")


def run(plan, state):
    raw = Path(plan).read_bytes()
    tasks = json.loads(raw)
    validate(tasks)
    path = Path(state)
    identity = digest(os.fsencode(os.getcwd()) + b'\0' + raw)
    with open(str(path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        data = json.loads(path.read_text()) if path.exists() else {
            "plan": identity, "deadline": time.time() + 2700,
            "jobs": {}, "passes": {}, "cache": {}}
        if data["plan"] != identity:
            raise ValueError("plan or working directory changed")
        jobs = data["jobs"]

        def save():
            tmp = path.with_suffix(path.suffix + ".tmp")
            with tmp.open("w") as stream:
                json.dump(data, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, path)

        def fingerprint(t):
            inputs = t.get("audit_inputs")
            if not inputs:
                return None
            files = [(p, digest(Path(p).read_bytes())) for p in inputs]
            return digest(json.dumps([t["run"], t.get("verify"), files]).encode())

        with futures.ThreadPoolExecutor(3) as pool:
            for phase in PHASES:
                if phase in data["passes"]:
                    continue
                batch = [t for t in tasks if t["phase"] == phase]
                active = {}
                for t in batch:
                    j = jobs.setdefault(t["id"], {"status": "run", "seconds": 0})
                    if j["status"] == "running":
                        j["status"] = "run" if t.get("readonly") or t.get("idempotent") else "uncertain"
                save()
                while True:
                    busy = set().union(*(v[1] for v in active.values()))
                    for t in batch:
                        k = t["id"]
                        j = jobs[k]
                        mode = j["status"]
                        if mode not in ("run", "verify") or k in active:
                            continue
                        if any(jobs[d]["status"] != "done" for d in t.get("needs", [])):
                            continue
                        resources = set(t.get("resources") or ["*"])
                        if busy and ("*" in busy or "*" in resources or busy & resources):
                            continue
                        remaining = data["deadline"] - time.time()
                        if remaining <= 0 or len(active) >= 3:
                            break
                        if mode == "run":
                            j["fingerprint"] = fingerprint(t)
                            if j["fingerprint"] in data["cache"]:
                                j.update(status="done", cached=True)
                                save()
                                continue
                        if j.get(mode, 0) >= 4:
                            j["status"] = "blocked"
                            save()
                            continue
                        j[mode] = j.get(mode, 0) + 1
                        if mode == "run":
                            j["status"] = "running"
                        save()
                        future = pool.submit(command, t[mode], min(480, remaining))
                        active[k] = (future, resources, t, mode)
                        busy.update(resources)
                    if not active:
                        break
                    futures.wait([v[0] for v in active.values()], return_when=futures.FIRST_COMPLETED)
                    for k, (future, _, t, mode) in list(active.items()):
                        if not future.done():
                            continue
                        del active[k]
                        j = jobs[k]
                        try:
                            code, seconds = future.result()
                        except OSError as exc:
                            j.update(status="blocked", error=str(exc))
                            save()
                            continue
                        j["seconds"] += seconds
                        j["code"] = code
                        if code == 0:
                            j["status"] = "verify" if mode == "run" and "verify" in t else "done"
                            if j["status"] == "done" and j["fingerprint"] and fingerprint(t) == j["fingerprint"]:
                                data["cache"][j["fingerprint"]] = k
                        elif code in (75, 124) and (mode == "verify" or t.get("readonly") or t.get("idempotent")) and j[mode] < 4:
                            j["status"] = mode
                        else:
                            j["status"] = "blocked"
                        save()
                rows = [jobs[t["id"]] for t in batch]
                if any(j["status"] != "done" for j in rows):
                    return 2
                data["passes"][phase] = dict(tasks=len(rows), cached=sum(bool(j.get("cached")) for j in rows),
                                              worker_seconds=sum(j["seconds"] for j in rows))
                save()
                print(phase, data["passes"][phase])
    return 0


if __name__ == "__main__":
    sys.exit(run(*sys.argv[1:]))
