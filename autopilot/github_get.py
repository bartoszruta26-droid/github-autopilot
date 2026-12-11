"""Bounded GitHub CLI GET transport for the explicitly authorized local runner.

Uses existing gh authorization only. No shell, credential discovery, login,
push or mutation. Linux/POSIX subprocess isolation is not a security sandbox.
"""
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import time
from urllib.parse import urlsplit, parse_qsl, quote

from autopilot.ci_wait import RetryAfter

MAX_RESPONSE=8*1024*1024


def _pairs(items):
    result={}
    for key,value in items:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key]=value
    return result


def _constant(value):
    raise ValueError("Nonfinite JSON constant")


def parse_response(raw, returncode):
    if not isinstance(raw,bytes):
        raise ValueError("Expected bounded HTTP response bytes")
    sep=b"\r\n\r\n" if b"\r\n\r\n" in raw else b"\n\n"
    if sep not in raw:
        raise OSError("GitHub CLI returned no HTTP response")
    header,body=raw.split(sep,1)
    lines=header.splitlines()
    if not lines or len(header)>65536:
        raise ValueError("Invalid response headers")
    status=re.fullmatch(rb"HTTP/(?:1\.[01]|2(?:\.0)?|3(?:\.0)?) ([0-9]{3})(?: .*)?",lines[0])
    if not status:
        raise OSError("Unrecognized GitHub response")
    status=int(status.group(1))
    retry=[]
    for line in lines[1:]:
        key,colon,value=line.partition(b":")
        if not colon:
            raise ValueError("Malformed response header")
        if key.lower()==b"retry-after":
            retry.append(value.strip())
    if status in (403,429) and len(retry)==1 and re.fullmatch(rb"[0-9]{1,5}",retry[0]):
        delay=int(retry[0])
        if 1<=delay<=86400:
            raise RetryAfter(delay)
    if status!=200 or returncode!=0:
        raise OSError("GitHub GET unavailable (HTTP "+str(status)+")")
    def finite_float(value):
        number=float(value)
        if not math.isfinite(number):
            raise ValueError("Nonfinite JSON number")
        return number
    result=json.loads(body,object_pairs_hook=_pairs,parse_constant=_constant,
                      parse_float=finite_float)
    if not isinstance(result,dict):
        raise ValueError("Expected GitHub JSON object")
    return result


class GHGet:
    def __init__(self, *, repo, ref, executable, max_response=MAX_RESPONSE):
        if (not isinstance(repo,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo)
                or any(x in (".","..") for x in repo.split("/"))):
            raise ValueError("Invalid repository scope")
        if (not isinstance(ref,str) or not ref.startswith("refs/heads/")
                or len(ref)>512 or not re.fullmatch(r"[A-Za-z0-9_./-]+",ref)
                or any(x in ("",".","..") for x in ref.split("/")) or ".." in ref):
            raise ValueError("Invalid ref scope")
        path=Path(executable)
        if not path.is_absolute():
            raise ValueError("Explicit absolute gh executable required")
        if type(max_response) is not int or not 1<=max_response<=MAX_RESPONSE:
            raise ValueError("Invalid response bound")
        self.executable=str(path)
        self.prefix="/repos/"+repo
        self.branch=ref[len("refs/heads/"):]
        self.max_response=max_response

    def _endpoint(self,url):
        if not isinstance(url,str) or len(url)>4096 or any(ord(x)<32 or ord(x)==127 for x in url):
            raise ValueError("Invalid GET endpoint")
        p=urlsplit(url)
        if p.scheme or p.netloc or p.fragment or not p.path.startswith(self.prefix+"/"):
            raise ValueError("GET outside repository scope")
        route=p.path[len(self.prefix):]
        if route=="/git/ref/heads/"+quote(self.branch,safe=""):
            valid=not p.query
        elif re.fullmatch(r"/git/commits/[a-f0-9]{40}|/actions/runs/[1-9][0-9]*",route):
            valid=not p.query
        elif re.fullmatch(r"/actions/workflows/[1-9][0-9]*/runs",route):
            items=parse_qsl(p.query,strict_parsing=True)
            args=dict(items)
            valid=(len(items)==len(args)==5 and set(args)=={"head_sha","branch","event","per_page","page"}
                   and re.fullmatch(r"[a-f0-9]{40}",args["head_sha"]) is not None
                   and args["branch"]==self.branch and args["event"] in ("push","pull_request","workflow_dispatch")
                   and args["per_page"]=="100" and re.fullmatch(r"(?:[1-9]|10)",args["page"]) is not None)
        elif re.fullmatch(r"/actions/runs/[1-9][0-9]*/attempts/[1-9][0-9]*/jobs",route):
            items=parse_qsl(p.query,strict_parsing=True)
            args=dict(items)
            valid=(len(items)==len(args)==2 and set(args)=={"page","per_page"}
                   and args["per_page"]=="100" and re.fullmatch(r"(?:[1-9]|10)",args["page"]) is not None)
        else:
            valid=False
        if not valid:
            raise ValueError("GET endpoint not allowed for CI evidence")
        return url.lstrip("/")

    def __call__(self,url,timeout):
        endpoint=self._endpoint(url)
        if (type(timeout) not in (int,float) or not math.isfinite(timeout) or not 0<timeout<=180):
            raise ValueError("Invalid GET timeout")
        if os.name!="posix":
            raise OSError("Bounded gh transport requires POSIX")
        env=dict(os.environ)
        env.pop("GH_DEBUG",None)
        env.update(GH_PROMPT_DISABLED="1",GH_PAGER="cat",GH_NO_UPDATE_NOTIFIER="1",
                   GH_NO_EXTENSION_UPDATE_NOTIFIER="1",NO_COLOR="1")
        deadline=time.monotonic()+timeout
        cmd=[self.executable,"api","--hostname","github.com","--method","GET","--include",
             "-H","Accept: application/vnd.github+json","-H","X-GitHub-Api-Version: 2022-11-28",
             endpoint]
        # Never log process output or inherited credentials; limit stdout
        # while reading, not only after it has already been allocated.
        with subprocess.Popen(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,env=env,start_new_session=True) as proc:
            try:
                raw=bytearray()
                with selectors.DefaultSelector() as selector:
                    selector.register(proc.stdout,selectors.EVENT_READ)
                    while True:
                        remaining=deadline-time.monotonic()
                        if remaining<=0 or not selector.select(remaining):
                            raise TimeoutError("GitHub GET deadline exceeded")
                        chunk=os.read(proc.stdout.fileno(),min(65536,self.max_response+1-len(raw)))
                        if not chunk:
                            break
                        raw.extend(chunk)
                        if len(raw)>self.max_response:
                            raise ValueError("GitHub GET response exceeds byte bound")
                remaining=deadline-time.monotonic()
                if remaining<=0:
                    raise TimeoutError("GitHub GET deadline exceeded")
                try:
                    status=proc.wait(timeout=remaining)
                except subprocess.TimeoutExpired as exc:
                    raise TimeoutError("GitHub GET deadline exceeded") from exc
            except BaseException:
                # The child was launched in its own group by this call.
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                raise
        return parse_response(bytes(raw),status)
