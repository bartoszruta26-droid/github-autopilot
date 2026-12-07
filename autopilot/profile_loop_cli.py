"""Explicit local multi-unit CLI; no remote CI or host service is activated."""
import argparse
import json
import os
from pathlib import Path
import sys
from autopilot.checkpoint import _unique_json_object, _reject_json_constant, _finite_json_float
from autopilot.local_worker import run_local_worker
from autopilot.operation_profiler import OperationProfiler
from autopilot.live_clock import observed_reporter
from autopilot.profile_loop import run_profile_loop, run_profile_command
from autopilot.profile_pass import DEFAULT_BATCH_STEPS
from autopilot.profile_runner import _read_roadmap, emit_profile_status
from autopilot.runner import stamp, emit_executor_wait
from autopilot.time_budget import commit_admission, DEFAULT_COMMIT_SECONDS


def make_local_verifier(executable, *, worktree, clock=stamp,
                        commit_seconds=DEFAULT_COMMIT_SECONDS):
    """Use a separately selected trusted executable, never a shell or model output.

    The verifier must independently inspect all criteria. It may return null
    if evidence is unavailable. The caller must trust its actual authorization;
    a distinct executable alone is not proof of independent verification.
    """
    if type(commit_seconds) is not int or not 1 <= commit_seconds <= DEFAULT_COMMIT_SECONDS:
        raise ValueError("Invalid verifier time limit")
    path=Path(executable)
    if not path.is_absolute() or not path.is_file() or not os.access(path,os.X_OK):
        raise ValueError("Explicit absolute executable verifier required")
    generator=os.environ.get("AUTOPILOT_EXECUTOR")
    if generator and Path(generator).is_file() and os.path.samefile(path,generator):
        raise ValueError("Verifier cannot be the same executable as generator")
    worktree=Path(worktree).resolve()
    def verify(cp,task_id):
        row=next(t for t in cp["tasks"] if t["id"]==task_id)
        admission=commit_admission(cp["timeBudget"],clock(),reserve_seconds=10,
                                   per_commit_seconds=commit_seconds)
        if not admission["admit"]:
            return None
        request={"repository":cp["repository"],"branch":cp["branch"],"head":cp["head"],
            "revision":cp["checkpointRevision"],"sessionId":cp.get("sessionId"),
            "deadlineAt":cp["timeBudget"]["deadlineAt"],"taskId":task_id,
            "operationKey":row["operationKey"],"commitSha":row.get("commitSha"),
            "acceptance":row["acceptance"]}
        prompt=json.dumps({"instruction":"Inspect the exact local effect and independently verify every criterion. Return the bound receipt with criteria [{criterion,evidence}] or null. Do not write, push, change permissions, or alter the checkpoint. Do not fabricate CI.",
                           "request":request},ensure_ascii=False,allow_nan=False)
        output=run_local_worker([str(path)],prompt=prompt,cwd=worktree,
                    timeout_seconds=admission["timeoutSeconds"],on_event=emit_executor_wait)
        receipt=json.loads(output,object_pairs_hook=_unique_json_object,
                    parse_constant=_reject_json_constant,parse_float=_finite_json_float)
        if receipt is not None and not isinstance(receipt,dict):
            raise ValueError("Invalid verifier receipt")
        return receipt
    return verify


class _ProfileArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        # argparse's message can include raw argument values. Keep them out of telemetry.
        emit_profile_status("ERR", "Invalid or incomplete arguments; see --help", stamp())
        self.exit(2)


def main(argv=None):
    parser=_ProfileArgumentParser(description=__doc__)
    parser.add_argument("--repo",required=True)
    parser.add_argument("--worktree",type=Path,required=True)
    parser.add_argument("--checkpoint",type=Path,required=True)
    parser.add_argument("--roadmap",type=Path,required=True)
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--verify-executable",type=Path,
                        help="Separately authorized trusted local verifier")
    parser.add_argument("--versions",type=int)
    parser.add_argument("--works",type=int)
    parser.add_argument("--tasks",type=int)
    parser.add_argument("--commits",type=int)
    parser.add_argument("--later-commits",type=int)
    parser.add_argument("--commit-seconds",type=int,default=DEFAULT_COMMIT_SECONDS)
    parser.add_argument("--max-steps",type=int,default=DEFAULT_BATCH_STEPS)
    parser.add_argument("--development-passes",type=int,
                        help="Bound total development passes across versions in this invocation")
    parser.add_argument("--repeat-pass-cycles",action="store_true",
                        help="Repeat explicit development pass cycles until the saved deadline")
    repeat=parser.add_mutually_exclusive_group()
    repeat.add_argument("--repeat-until-deadline",action="store_true",default=None,
                        help="Repeat verified local batches within the existing checkpoint deadline")
    repeat.add_argument("--single-batch",dest="repeat_until_deadline",action="store_false",default=None,
                        help="Explicitly stop at a single bounded batch")
    args=parser.parse_args(argv)
    report=observed_reporter(emit_profile_status)
    try:
        profiler=OperationProfiler()
        if report("PLAN","Initialize local profile command",stamp()) is True:
            profiler.local_emission()
        if args.verify_executable is not None and not args.execute:
            raise ValueError("Explicit execution is required for a verifier")
        cfg=_read_roadmap(args.roadmap)
        verifier=(make_local_verifier(args.verify_executable,worktree=args.worktree,
                                      commit_seconds=args.commit_seconds)
                  if args.verify_executable is not None else None)
        repeat_enabled=args.execute if args.repeat_until_deadline is None else args.repeat_until_deadline
        if args.repeat_pass_cycles and args.development_passes is None:
            raise ValueError("Explicit development pass count required for cycles")
        if args.development_passes is not None and not repeat_enabled:
            raise ValueError("Development pass cap requires command repetition")
        runner=run_profile_command if repeat_enabled else run_profile_loop
        command_options=({"development_passes":args.development_passes}
                         if args.development_passes is not None else {})
        if args.repeat_pass_cycles:
            command_options["repeat_pass_cycles"]=True
        result=runner(args.worktree,args.repo,args.checkpoint,
            roadmap=cfg["roadmap"],repair_ids=cfg["repairIds"],execute=args.execute,
            verify_effect=verifier,verification_authorized=verifier is not None,
            max_steps=args.max_steps,versions=args.versions,works=args.works,
            tasks=args.tasks,commits=args.commits,later_commits=args.later_commits,
            commit_seconds=args.commit_seconds,report=report,
            profiler=profiler,**command_options)
    except (OSError,ValueError,RuntimeError) as exc:
        report("ERR","Local loop stopped: "+type(exc).__name__+
                            "; reconcile private checkpoint",stamp())
        return 2
    print(json.dumps(result,ensure_ascii=False,allow_nan=False,sort_keys=True))
    return 0 if result["status"] in {"COMPLETE","PLAN_ONLY"} else 1


if __name__=="__main__":
    sys.exit(main())
