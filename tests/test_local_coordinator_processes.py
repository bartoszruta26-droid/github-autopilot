"""AP-006/031: actual independent local processes, not ChatGPT sessions."""
import multiprocessing as mp
from pathlib import Path
import tempfile
import unittest
from autopilot.local_coordinator import LocalCoordinator, CoordinatorConflict

HEAD="a"*40

def _contend(path,session,worker,task,gate,out):
    try:
        local=LocalCoordinator(path)
        gate.wait(timeout=30)
        try:
            claim=local.claim(session,task,worker_id=worker,expected_revision=0,
                              observed_head=HEAD,authorized=True,lease_seconds=30)
            out.put(("won",worker,claim["revision"],claim["attempts"]))
        except CoordinatorConflict:
            out.put(("conflict",worker,None,None))
    except BaseException as exc:
        out.put(("error",worker,type(exc).__name__,None))
        raise

def _lost_owner(path,session,worker,task,pipe):
    local=LocalCoordinator(path)
    claim=local.claim(session,task,worker_id=worker,expected_revision=0,
                      observed_head=HEAD,authorized=True,lease_seconds=30)
    pipe.send((claim["revision"],claim["lease"]["generation"]))
    pipe.close()
    # Process exits without a result/receipt. No remote write was performed.

class ProcessContentionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"coordinator.sqlite"
        self.store=LocalCoordinator(self.path)
        self.ctx=mp.get_context("spawn")
    def register(self,branch,worker):
        return self.store.register_session(repository="owner/repo",branch=branch,
                   session_id="session-"+worker,worker_id=worker,authorized=True)
    def task(self,key,worker,op):
        return self.store.register_task(key,worker_id=worker,task_id=op,
                        operation_key=op,head=HEAD,authorized=True)["taskKey"]
    def cleanup_processes(self,processes):
        for p in processes:
            if p.is_alive(): p.terminate()
            p.join(5)
            if p.is_alive(): p.kill();p.join(5)
    def test_same_branch_one_winner_3_6_12_processes(self):
        for n in (3,6,12):
            with self.subTest(workers=n):
                branch="shared-"+str(n)
                keys=[self.register(branch,"w"+str(i)) for i in range(n)]
                task=self.task(keys[0],"w0","op-"+str(n))
                gate=self.ctx.Barrier(n);out=self.ctx.Queue()
                processes=[self.ctx.Process(target=_contend,
                    args=(self.path,keys[i],"w"+str(i),task,gate,out)) for i in range(n)]
                try:
                    for p in processes:p.start()
                    results=[out.get(timeout=40) for _ in processes]
                    for p in processes:p.join(10)
                    self.assertTrue(all(p.exitcode==0 for p in processes),results)
                    self.assertEqual(sum(r[0]=="won" for r in results),1,results)
                    self.assertEqual(sum(r[0]=="conflict" for r in results),n-1,results)
                    won=next(r for r in results if r[0]=="won")
                    self.assertEqual(won[2:],(1,1))
                    record=LocalCoordinator(self.path).task(keys[0],task,worker_id="w0",authorized=True)
                    self.assertEqual((record["state"],record["attempts"]),("CLAIMED",1))
                finally:
                    self.cleanup_processes(processes)
                    out.close();out.join_thread()
    def test_independent_branches_all_claim(self):
        n=6
        keys=[self.register("isolated-"+str(i),"w"+str(i)) for i in range(n)]
        tasks=[self.task(k,"w"+str(i),"independent-"+str(i)) for i,k in enumerate(keys)]
        gate=self.ctx.Barrier(n);out=self.ctx.Queue()
        processes=[self.ctx.Process(target=_contend,args=(self.path,k,"w"+str(i),tasks[i],gate,out))
                   for i,k in enumerate(keys)]
        try:
            for p in processes:p.start()
            results=[out.get(timeout=40) for _ in processes]
            for p in processes:p.join(10)
            self.assertTrue(all(p.exitcode==0 for p in processes),results)
            self.assertEqual(sum(r[0]=="won" for r in results),n,results)
        finally:
            self.cleanup_processes(processes)
            out.close();out.join_thread()
    def test_process_exit_preserves_claim_until_independent_reconciliation(self):
        owner=self.register("lost","owner")
        verifier=self.register("lost","verifier")
        other=self.register("lost","other")
        task=self.task(owner,"owner","lost-op")
        second=self.task(other,"other","next-op")
        recv,send=self.ctx.Pipe(duplex=False)
        p=self.ctx.Process(target=_lost_owner,args=(self.path,owner,"owner",task,send))
        try:
            p.start();send.close()
            self.assertTrue(recv.poll(30))
            revision,generation=recv.recv()
            p.join(10);self.assertEqual(p.exitcode,0)
            local=LocalCoordinator(self.path)
            self.assertEqual(local.task(owner,task,worker_id="owner",authorized=True)["state"],"CLAIMED")
            with self.assertRaises(CoordinatorConflict):
                local.claim(other,second,worker_id="other",expected_revision=0,observed_head=HEAD,authorized=True)
            with self.assertRaises(CoordinatorConflict):
                local.reconcile_absence(verifier,task,worker_id="verifier",expected_revision=revision,
                    observed_head=HEAD,effect_absent=True,executor_stopped=False,
                    evidence_id="unconfirmed",authorized=True,authenticated=True)
            # This fixture has no external transport or remote effect; process exit observed.
            ready=local.reconcile_absence(verifier,task,worker_id="verifier",expected_revision=revision,
                observed_head=HEAD,effect_absent=True,executor_stopped=True,
                evidence_id="local-exit-no-effect",authorized=True,authenticated=True)
            self.assertEqual((ready["state"],ready["attempts"]),("READY",1))
            next_claim=local.claim(owner,task,worker_id="owner",expected_revision=ready["revision"],
                                  observed_head=HEAD,authorized=True)
            self.assertGreater(next_claim["lease"]["generation"],generation)
        finally:
            recv.close();send.close();self.cleanup_processes([p])

if __name__=="__main__":
    unittest.main()
