"""Read-only, exact-source GitHub Actions observations for CI-WAIT.

The explicitly authorized caller supplies a GET-only JSON transport that
honors its timeout. No push, permission change, token discovery or execution.
"""
import re
import time
from urllib.parse import quote, urlencode
from autopilot.ci_diagnostics import diagnose_required_workflows
from autopilot.time_budget import _instant

MAX_PAGES=10
PAGE_SIZE=100


def _sha(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-f0-9]{40}",value):
        raise ValueError("Invalid source SHA")
    return value


def _positive(value):
    if type(value) is not int or value<1:
        raise ValueError("Invalid GitHub identity")
    return value


def _snapshot_run(run):
    # A transport may reuse a response object; do not let a later read
    # change the earlier identity or timestamp used to confirm evidence.
    record=dict(run)
    for key in ("repository", "head_repository"):
        identity=record.get(key)
        if isinstance(identity,dict):
            record[key]=dict(identity)
    return record


class GitHubCIReader:
    def __init__(self, *, repo, ref, requirements, event, get_json, max_pages=MAX_PAGES):
        if (not isinstance(repo,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo)
                or any(x in (".","..") for x in repo.split("/"))):
            raise ValueError("Invalid repository scope")
        if (not isinstance(ref,str) or not ref.startswith("refs/heads/")
                or len(ref)>512 or not re.fullmatch(r"[A-Za-z0-9_./-]+",ref)
                or any(x in ("",".","..") for x in ref.split("/")) or ".." in ref):
            raise ValueError("Invalid branch scope")
        if event not in ("push","pull_request","workflow_dispatch"):
            raise ValueError("Explicit workflow event required")
        diagnose_required_workflows("0"*40,requirements=requirements,observations={})
        if not callable(get_json) or type(max_pages) is not int or not 1<=max_pages<=MAX_PAGES:
            raise ValueError("Invalid observation transport or page bound")
        self.repo,self.ref,self.branch=repo,ref,ref[len("refs/heads/"):]
        self.requirements={k:tuple(v) for k,v in requirements.items()}
        self.event,self.get_json,self.max_pages=event,get_json,max_pages
        self.prefix="/repos/"+repo

    def _scope(self,repo,ref):
        if repo!=self.repo or ref!=self.ref:
            raise ValueError("CI observation outside authorized scope")

    def _request(self,timeout):
        if type(timeout) is not int or not 1<=timeout<=180:
            raise ValueError("Invalid observation timeout")
        deadline=time.monotonic()+timeout
        def get(path,params=None):
            left=deadline-time.monotonic()
            if left<=0:
                raise TimeoutError("GitHub observation budget exhausted")
            url=self.prefix+path+("?" + urlencode(params) if params else "")
            result=self.get_json(url,left)
            if time.monotonic()>=deadline:
                raise TimeoutError("GitHub observation exceeded budget")
            if not isinstance(result,dict):
                raise ValueError("Expected GitHub JSON object")
            return result
        return get

    def read_ref(self,repo,ref,timeout):
        self._scope(repo,ref)
        get=self._request(timeout)
        path="/git/ref/heads/"+quote(self.branch,safe="")
        def head():
            record=get(path)
            obj=record.get("object")
            if record.get("ref")!=ref or not isinstance(obj,dict) or obj.get("type")!="commit":
                raise ValueError("Unconfirmed branch reference")
            return _sha(obj.get("sha"))
        first=head()
        commit=get("/git/commits/"+first)
        if commit.get("sha")!=first:
            raise ValueError("Unconfirmed commit object")
        tree_object=commit.get("tree")
        if not isinstance(tree_object,dict):
            raise ValueError("Unconfirmed commit tree")
        tree=_sha(tree_object.get("sha"))
        if head()!=first:
            raise ValueError("Branch changed during observation")
        return first,tree

    def _pages(self,get,path,key,params):
        pages=[]
        runs=[]
        first_page_by_id={}
        jobs_only=key=="jobs"
        kind = "JOB" if jobs_only else "RUN"
        snapshot=dict if jobs_only else _snapshot_run
        for page in range(1,self.max_pages+1):
            response=get(path,{**params,"per_page":PAGE_SIZE,"page":page})
            total,rows=response.get("total_count"),response.get(key)
            limit = self.max_pages * PAGE_SIZE
            if type(total) is not int or total < 0:
                raise ValueError(f"Invalid CI inventory {kind} (page {page}): invalid total_count")
            if total > limit:
                raise ValueError(
                    f"Unbounded CI inventory {kind} (page {page}): total_count exceeds limit {limit}"
                )
            if page==1:
                observed_total=total
            elif total!=observed_total:
                raise ValueError(
                    f"CI inventory changed (page {page}, first count {observed_total}, "
                    f"observed count {total})"
                )
            expected_rows=min(PAGE_SIZE,max(0,total-(page-1)*PAGE_SIZE))
            if not isinstance(rows,list):
                raise ValueError(f"Incomplete CI inventory page {page}: rows are not a list")
            if len(rows)!=expected_rows:
                raise ValueError(
                    f"Incomplete CI inventory page {page}: expected {expected_rows} rows, "
                    f"observed {len(rows)}"
                )
            # Freeze rows while checking their identities. Page keys and
            # lengths already match the controlled requests above, so no
            # flattening pass is needed before returning job page evidence.
            detached=[]
            for index, row in enumerate(rows, start=1):
                if not isinstance(row,dict):
                    raise ValueError(f"Invalid CI inventory {kind} (page {page}, row {index}): not an object")
                try:
                    identity=_positive(row.get("id"))
                except ValueError:
                    raise ValueError(f"Invalid CI inventory {kind} (page {page}, row {index}): invalid id") from None
                first_page = first_page_by_id.get(identity)
                if first_page is not None:
                    scope = "ON_PAGE" if first_page == page else "ACROSS_PAGES"
                    raise ValueError(
                        f"Incomplete CI inventory: DUPLICATE_{kind}_{scope} "
                        f"(first page {first_page}, observed page {page})"
                    )
                first_page_by_id[identity] = page
                detached.append(snapshot(row))
            if jobs_only:
                pages.append({"page":page,"total_count":total,"jobs":detached})
            else:
                runs.extend(detached)
            if page*PAGE_SIZE>=total:
                break
        return pages,runs

    def _latest(self,get,workflow,sha):
        path="/actions/workflows/"+str(workflow)+"/runs"
        _,runs=self._pages(get,path,"workflow_runs",
            {"head_sha":sha,"branch":self.branch,"event":self.event})
        number_rows={}
        latest=None
        latest_number=0
        for index, row in enumerate(runs, start=1):
            origin=row.get("repository")
            head_origin=row.get("head_repository")
            scope_fields = (
                ("workflow_id", type(row.get("workflow_id")) is int and row["workflow_id"] == workflow),
                ("head_sha", row.get("head_sha") == sha),
                ("head_branch", row.get("head_branch") == self.branch),
                ("event", row.get("event") == self.event),
                ("head_repository", isinstance(head_origin, dict) and head_origin.get("full_name") == self.repo),
                ("repository", isinstance(origin, dict) and origin.get("full_name") == self.repo),
            )
            for field, matches in scope_fields:
                if not matches:
                    raise ValueError(
                        f"Workflow outside exact source scope (inventory row {index}, field {field})"
                    )
            try:
                number=_positive(row.get("run_number"))
            except ValueError:
                raise ValueError(f"Invalid workflow run number (inventory row {index})") from None
            try:
                _positive(row.get("run_attempt"))
            except ValueError:
                raise ValueError(f"Invalid workflow run attempt (inventory row {index})") from None
            if number in number_rows:
                raise ValueError(
                    f"Ambiguous workflow run number (inventory rows {number_rows[number]} and {index})"
                )
            number_rows[number]=index
            if number>latest_number:
                latest,latest_number=row,number
        # _pages already detached every row, including its repository identities.
        return latest

    def observe(self,repo,ref,sha,timeout):
        self._scope(repo,ref)
        _sha(sha)
        get=self._request(timeout)
        observations={}
        identity_fields=("id","workflow_id","head_sha","head_branch","event","run_number")
        state_fields=("run_attempt","status","conclusion")
        for workflow in sorted(self.requirements):
            selected=self._latest(get,workflow,sha)
            if selected is None:
                continue
            rid=_positive(selected.get("id"))
            attempt=_positive(selected.get("run_attempt"))
            path="/actions/runs/"+str(rid)
            first=_snapshot_run(get(path))
            def same_identity(a,b):
                if b is None or any(
                    type(a.get(k)) is not type(b.get(k)) or a.get(k) != b.get(k)
                    for k in identity_fields
                ):
                    return False
                # List and detail responses may contain different optional
                # attributes; the identities themselves must be confirmed.
                for snapshot in (a, b):
                    for key in ("repository", "head_repository"):
                        identity = snapshot.get(key)
                        if not isinstance(identity, dict) or identity.get("full_name") != self.repo:
                            return False
                return True

            # A workflow can expose the same instant with different offsets in
            # list and detail reads. Reuse only validated values from this pair
            # of inventory/detail comparisons, never across observations.
            parsed_updates = {}

            def update_instant(value):
                if not isinstance(value, str):
                    raise ValueError("Invalid GitHub update timestamp")
                if value not in parsed_updates:
                    parsed_updates[value] = _instant(value)
                return parsed_updates[value]

            def same(a,b):
                if not same_identity(a,b) or any(
                    type(a.get(k)) is not type(b.get(k)) or a.get(k) != b.get(k)
                    for k in state_fields
                ):
                    return False
                before, after = a.get("updated_at"), b.get("updated_at")
                if before == after:
                    # An unchanged invalid value is still assessed by the
                    # downstream diagnostic and never proves CI success.
                    return True
                try:
                    return update_instant(before) == update_instant(after)
                except ValueError:
                    return False
            if not same(selected,first):
                continue
            # Pending runs need no jobs yet; a stable run pair is still required.
            pages=[]
            if first.get("status")=="completed":
                pages,_=self._pages(get,path+"/attempts/"+str(attempt)+"/jobs","jobs",{})
            after=_snapshot_run(get(path))
            latest=self._latest(get,workflow,sha)
            if not same_identity(first,after) or not same(after,latest):
                continue
            # Keep paired evidence if this exact run changed. The diagnosis
            # reports an interrupted observation without accepting stale jobs.
            observations[workflow]={"run":first,"runAfter":after,"jobPages":pages,"pageSize":PAGE_SIZE}
        return observations
