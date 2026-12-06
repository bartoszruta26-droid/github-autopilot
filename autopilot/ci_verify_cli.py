"""Verify a published GitHub commit with real, bounded CI polling.

This standalone read-only command deliberately does not publish local commits.
Use an explicitly authorized gh executable and a private state directory.
"""
import argparse
import json
import os
from pathlib import Path
import stat
import time

from autopilot.ci_wait import CheckpointWriteError, wait_for_ci
from autopilot.concurrency import exclusive_file_lock
from autopilot.github_ci_reader import GitHubCIReader
from autopilot.github_get import GHGet
from autopilot.runner import stamp, write_json, emit_ci_wait
from autopilot.profile_runner import emit_profile_status
from autopilot.time_budget import start_budget, validate_budget

MAX_CHECKPOINT_BYTES=1024*1024


def _pairs(items):
    result={}
    for key,value in items:
        if key in result:
            raise ValueError("Duplicate checkpoint key")
        result[key]=value
    return result


def _constant(value):
    raise ValueError("Nonfinite checkpoint constant")


def _load(path):
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_uid!=os.geteuid()
                or before.st_nlink!=1 or before.st_mode&0o077
                or not 1<=before.st_size<=MAX_CHECKPOINT_BYTES):
            raise ValueError("Expected private bounded CI checkpoint")
        raw=f.read(before.st_size+1)
        after=os.fstat(f.fileno())
        current=path.lstat()
        def identity(s):
            return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if len(raw)!=before.st_size or identity(before)!=identity(after) or identity(before)!=identity(current):
            raise ValueError("CI checkpoint changed while reading")
    row=json.loads(raw,object_pairs_hook=_pairs,parse_constant=_constant)
    if not isinstance(row,dict):
        raise ValueError("Invalid CI checkpoint")
    return row


def verify_published(reader, *, head, tree, state_dir, minutes=None, resume=False,
                     clock=stamp, sleep=time.sleep, max_checks=None, on_wait=None,
                     started_at=None):
    if not isinstance(reader,GitHubCIReader) or type(resume) is not bool:
        raise ValueError("Explicit scoped reader and resume choice required")
    if resume and (minutes is not None or started_at is not None):
        raise ValueError("Resume must preserve the original deadline")
    path=Path(state_dir).absolute()
    if path!=path.resolve():
        raise ValueError("CI state directory must not traverse symlinks")
    info=path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o077:
        raise ValueError("CI state directory must be owner-only")
    checkpoint=path/"ci-checkpoint.json"
    scope={"repository":reader.repo,"ref":reader.ref,"event":reader.event,
           "headSha":head,"treeSha":tree,
           "requirements":[[key,list(reader.requirements[key])] for key in sorted(reader.requirements)]}
    def check_namespace():
        current=path.lstat()
        if (path!=path.resolve() or not stat.S_ISDIR(current.st_mode)
                or current.st_uid!=os.geteuid() or current.st_mode&0o077
                or (current.st_dev,current.st_ino)!=(info.st_dev,info.st_ino)):
            raise ValueError("CI state directory identity or privacy changed")

    def guarded_read(callback, *args):
        try:
            check_namespace()
        except (OSError,ValueError) as exc:
            # Namespace loss is not a transient provider failure.
            raise CheckpointWriteError("CI state namespace no longer trusted") from exc
        return callback(*args)

    with exclusive_file_lock(path/"ci-verify"):
        check_namespace()
        saved=_load(checkpoint)
        if resume:
            if not saved or saved.get("schema")!="PUBLISHED-CI-1" or saved.get("scope")!=scope:
                raise ValueError("No matching published-CI checkpoint")
            prior=saved.get("wait")
            if not isinstance(prior,dict) or prior.get("state") not in ("WAIT_CI","PENDING_CI"):
                raise ValueError("Terminal checkpoint requires a new state directory and explicit fresh verification")
            budget=prior.get("budget")
            validate_budget(budget)
            max_checks=prior.get("maxChecks")
        else:
            if saved is not None:
                raise ValueError("Existing checkpoint requires explicit resume or a new state directory")
            prior=None
            budget=start_budget(clock() if started_at is None else started_at,
                                minutes=32 if minutes is None else minutes)

        def persist(snapshot):
            record={"schema":"PUBLISHED-CI-1","scope":scope,"wait":snapshot}
            raw=json.dumps(record,ensure_ascii=False,allow_nan=False,indent=2).encode("utf-8")
            if len(raw)+1>MAX_CHECKPOINT_BYTES:
                raise ValueError("CI checkpoint exceeds byte bound")
            check_namespace()
            write_json(checkpoint,record)

        return wait_for_ci(expected_head=head,expected_tree=tree,requirements=reader.requirements,
                           budget=budget,observe=lambda timeout:guarded_read(reader.observe,scope["repository"],scope["ref"],head,timeout),
                           read_ref=lambda timeout:guarded_read(reader.read_ref,scope["repository"],scope["ref"],timeout),
                           clock=clock,sleep=sleep,persist=persist,max_checks=max_checks,resume=prior,on_wait=on_wait)


def parse_requirements(items):
    requirements={}
    for item in items:
        key,sep,name=item.partition(":")
        if not sep or not key.isascii() or not key.isdecimal() or len(key)>19 or int(key)<1 or not name:
            raise ValueError("Required workflow must be ID:job-name")
        names=requirements.setdefault(int(key),[])
        if name in names:
            raise ValueError("Duplicate required job")
        names.append(name)
    return requirements


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("repo","ref","head","tree","event","gh","state-dir"):
        parser.add_argument("--"+key,required=True)
    parser.add_argument("--require",action="append",required=True,metavar="WORKFLOW_ID:JOB")
    parser.add_argument("--minutes",type=int)
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    initial=stamp()
    emit_profile_status("PLAN","Initialize published CI verification",initial)
    requirements=parse_requirements(args.require)
    transport=GHGet(repo=args.repo,ref=args.ref,executable=args.gh)
    reader=GitHubCIReader(repo=args.repo,ref=args.ref,requirements=requirements,event=args.event,get_json=transport)
    result=verify_published(reader,head=args.head,tree=args.tree,state_dir=args.state_dir,
                            minutes=args.minutes,resume=args.resume,on_wait=emit_ci_wait,
                            started_at=None if args.resume else initial)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0 if result["state"]=="CI_PASS" else 2 if result["state"]=="PENDING_CI" else 1


if __name__=="__main__":
    raise SystemExit(main())
