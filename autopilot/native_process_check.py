"""Actual Linux adapter integration, trusted synthetic executables only."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from autopilot.native_compare import fixtures
from autopilot.native_identity import MAGIC, canonicalize_frame
from autopilot.native_process_adapter import dispatch, NativeProcessError

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary",required=True,type=Path)
    parser.add_argument("--sha256",required=True)
    parser.add_argument("--source-sha",required=True)
    a=parser.parse_args()
    if len(a.source_sha)!=40 or any(c not in "0123456789abcdef" for c in a.source_sha):
        raise ValueError("Pinned SHA required")
    valid=invalid=0
    for frame in fixtures():
        try:
            expected=canonicalize_frame(frame)
        except ValueError:
            try: dispatch(frame,binary=a.binary,expected_sha256=a.sha256,authorized=True)
            except ValueError: invalid+=1
            else: raise RuntimeError("Invalid input accepted")
        else:
            out,receipt=dispatch(frame,binary=a.binary,expected_sha256=a.sha256,authorized=True)
            if out!=expected or receipt["backend"]!="native-process": raise RuntimeError("Native parity failure")
            valid+=1
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"fixture"
        def run(code,timeout=10):
            data=("#!/usr/bin/python3\n"+code).encode()
            path.write_bytes(data)
            return dispatch(MAGIC,binary=path,expected_sha256=hashlib.sha256(data).hexdigest(),
                            authorized=True,timeout_seconds=timeout)
        _,receipt=run("import resource,sys\nassert resource.getrlimit(resource.RLIMIT_AS)==(268435456,)*2\nassert resource.getrlimit(resource.RLIMIT_FSIZE)==(1048576,)*2\nassert resource.getrlimit(resource.RLIMIT_CORE)==(0,0)\nsys.stdout.buffer.write(b'APNC1\\n')\n")
        if receipt["backend"]!="native-process": raise RuntimeError("Limit fixture did not execute")
        failures=0
        for code,timeout in (("import time\ntime.sleep(3)\n",1),
                             ("import sys\nsys.stdout.buffer.write(b'x'*1048577)\n",10),
                             ("import sys\nsys.stdout.buffer.write(b'wrong')\n",10)):
            try: run(code,timeout)
            except NativeProcessError: failures+=1
            else: raise RuntimeError("Native failure was hidden")
    print(json.dumps({"schema":"AP109-PROCESS-1","sourceSha":a.source_sha,
          "binarySha256":a.sha256,"validNativeCases":valid,"invalidRejectedBeforeLaunch":invalid,
          "resourceCeilingsVerified":True,"failureFixturesRejected":failures,
          "productionEnabled":False,"hostSpeedup":None,"observation":"SYNTHETIC"},sort_keys=True))

if __name__=="__main__":
    main()
