"""Linux standalone executor for trusted local plans. Run with python3 -m autopilot.auto_x3 PLAN STATE."""
import argparse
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
import tempfile

PHASES = ("repair", "develop", "optimize")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(256 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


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
    if not isinstance(tasks, list):
        raise ValueError("expected a list of tasks")
    seen = {}
    for task in tasks:
        if not isinstance(task, dict) or not {"id", "phase", "run"} <= task.keys():
            raise ValueError("expected task with id, phase and run")
        for flag in ("readonly", "idempotent"):
            if flag in task and type(task[flag]) is not bool:
                raise ValueError(f"{flag} must be a JSON boolean")
        needs = task.get("needs", [])
        if not isinstance(needs, list) or not all(isinstance(dep, str) for dep in needs):
            raise ValueError("needs must be a list of task ids")
        key, phase = task["id"], PHASES.index(task["phase"])
        if not isinstance(key, str) or not key or key in seen:
            raise ValueError("invalid or duplicate id")
        if any(dep not in seen or seen[dep] > phase for dep in needs):
            raise ValueError("dependencies must precede task")
        seen[key] = phase
        for argv in [task["run"]] + ([task["verify"]] if "verify" in task else []):
            if not isinstance(argv, list) or not argv or not all(isinstance(s, str) and "\x00" not in s for s in argv) or not argv[0]:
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
    return _execute(tasks, raw, state, PHASES)


def repeat(argv, count, state, *, pause_after=None, resume=False):
    """Run one argv sequentially. Never silently retry a failed or uncertain write."""
    if type(count) is not int or not 1 <= count <= 100:
        raise ValueError("repeat count must be between 1 and 100")
    if pause_after is not None and (type(pause_after) is not int or not 1 <= pause_after < count):
        raise ValueError("pause-after must be between 1 and N-1")
    validate([{"id": "command", "phase": "repair", "run": argv}])
    phases = tuple(f"repeat-{i}" for i in range(1, count + 1))
    tasks = [{"id": name, "phase": name, "run": argv} for name in phases]
    raw = b"repeat-v1\0" + json.dumps([count, argv]).encode()
    return _execute(tasks, raw, state, phases, count, pause_after, resume)


def request_pause(state):
    """Request a stop at the next verified boundary without interrupting a child."""
    path = Path(state)
    data = json.loads(path.read_text())
    if not data.get("repetitions") or len(data["passes"]) >= data["repetitions"]:
        raise ValueError("expected an unfinished repeat series")
    if data.get("paused"):
        return
    marker = Path(str(path) + ".pause")
    # Publish a fully written request without replacing an existing file.
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent) as tmp:
        tmp.write(data["plan"])
        tmp.flush()
        try:
            os.link(tmp.name, marker)
        except FileExistsError:
            if marker.read_text() != data["plan"]:
                raise ValueError("pause marker belongs to another series")


def _execute(tasks, raw, state, phases, repetitions=None, pause_after=None, resume=False):
    path = Path(state)
    identity = digest(os.fsencode(os.getcwd()) + b'\0' + raw)
    with open(str(path) + ".lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        data = json.loads(path.read_text()) if path.exists() else {
            "plan": identity, "deadline": time.time() + 2700,
            "jobs": {}, "passes": {}, "cache": {}}
        if data["plan"] != identity:
            raise ValueError("plan or working directory changed")
        if repetitions is not None:
            data["repetitions"] = repetitions
            marker = Path(str(path) + ".pause")
            if resume:
                if not data.get("paused"):
                    raise ValueError("series is not paused")
                if time.time() >= data["deadline"]:
                    raise ValueError("original deadline expired")
                data["paused"] = False
            elif data.get("paused"):
                return 3
            if pause_after is not None:
                if pause_after <= len(data["passes"]):
                    raise ValueError("pause-after must exceed completed count")
                data["pauseAfter"] = pause_after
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
            files = [(p, file_digest(p)) for p in inputs]
            return digest(json.dumps([t["run"], t.get("verify"), files]).encode())

        with futures.ThreadPoolExecutor(3) as pool:
            for phase in phases:
                if phase in data["passes"]:
                    continue
                if repetitions is not None:
                    requested = marker.exists() and marker.read_text() == identity
                    scheduled = data.get("pauseAfter") == len(data["passes"])
                    # Reconcile a previously started action before considering a pause.
                    if (requested or scheduled) and phase not in jobs:
                        if scheduled:
                            data.pop("pauseAfter")
                        data["paused"] = True
                        save()
                        if requested:
                            marker.unlink(missing_ok=True)
                        print(f"Paused {len(data['passes'])}/{repetitions}", flush=True)
                        return 3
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
                            try:
                                j["fingerprint"] = fingerprint(t)
                            except OSError as exc:
                                j.update(status="blocked", error=str(exc))
                                save()
                                continue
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
                            if j["status"] == "done" and j["fingerprint"]:
                                try:
                                    if fingerprint(t) == j["fingerprint"]:
                                        data["cache"][j["fingerprint"]] = k
                                    else:
                                        j.update(status="blocked", error="audit inputs changed")
                                except OSError as exc:
                                    j.update(status="blocked", error=str(exc))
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
                if repetitions is None:
                    print(phase, data["passes"][phase])
                else:
                    if len(data["passes"]) == repetitions and marker.exists() and marker.read_text() == identity:
                        marker.unlink(missing_ok=True)
                    print(f"Completed {len(data['passes'])}/{repetitions}", flush=True)
    return 0


def status(state):
    """Read one atomic snapshot without acquiring the executor lock or running jobs."""
    data = json.loads(Path(state).read_text())
    rows = data["jobs"]
    total = data.get("repetitions")
    phases = PHASES if total is None else tuple(f"repeat-{i}" for i in range(1, total + 1))
    complete = all(phase in data["passes"] for phase in phases)
    now = time.time()
    remaining = max(0, int(data["deadline"] - now))
    marker = Path(str(state) + ".pause")
    pending = False
    if total is not None and not complete and not data.get("paused"):
        try:
            pending = marker.read_text() == data["plan"]
        except FileNotFoundError:
            pass
    return {
        "complete": complete,
        "mode": "AUTO_X3" if total is None else "REPEAT",
        "target": len(phases),
        "completed": len(data["passes"]),
        "completedPhases": [phase for phase in phases if phase in data["passes"]],
        "nextPhase": next((p for p in phases if p not in data["passes"]), None),
        "remainingSeconds": remaining,
        "deadlineExpired": now >= data["deadline"],
        "paused": bool(data.get("paused")),
        "pauseRequested": pending,
        "pauseAfter": data.get("pauseAfter"),
        "jobs": {key: {field: row[field] for field in
                       ("status", "run", "verify", "seconds", "cached", "code") if field in row}
                 for key, row in rows.items()},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--repeat", type=int, metavar="N",
                       help="Run STATE -- COMMAND [ARG ...] N times in sequence (1..100)")
    modes.add_argument("--status", metavar="STATE", help="Print checkpoint JSON without execution")
    modes.add_argument("--pause", metavar="STATE", help="Request a pause between repetitions")
    parser.add_argument("--pause-after", type=int, metavar="K", help="Pause at K total completions")
    parser.add_argument("--resume", action="store_true", help="Resume a paused --repeat series")
    parser.add_argument("paths", nargs="*", metavar="PATH")
    args = parser.parse_args(argv)
    try:
        if args.repeat is not None:
            if len(args.paths) < 2:
                parser.error("expected --repeat N STATE -- COMMAND [ARG ...]")
            return repeat(args.paths[1:], args.repeat, args.paths[0],
                          pause_after=args.pause_after, resume=args.resume)
        if args.resume or args.pause_after is not None:
            parser.error("--resume and --pause-after require --repeat")
        if args.pause is not None:
            if args.paths:
                parser.error("--pause accepts only a state file")
            request_pause(args.pause)
            return 0
        if args.status is not None:
            if args.paths:
                parser.error("--status accepts only a state file")
            print(json.dumps(status(args.status), sort_keys=True))
            return 0
        if len(args.paths) != 2:
            parser.error("expected PLAN STATE")
        return run(*args.paths)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
