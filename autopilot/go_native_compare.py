"""Same-runner Go/Rust/C++/SSE2/Python benchmark for the pure APNC1 contract."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
from autopilot.native_compare import WORKLOADS,differential,benchmark

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("go","rust","cpp","asm"): p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--source-sha",required=True)
    a=p.parse_args()
    if len(a.source_sha)!=40 or any(c not in "0123456789abcdef" for c in a.source_sha):
        raise ValueError("Pinned SHA required")
    bins={n:getattr(a,n).resolve(strict=True) for n in ("go","rust","cpp","asm")}
    commands={"go":[str(bins["go"])],"goMemoized":[str(bins["go"]),"--memoized"],
              "rust":[str(bins["rust"])],"rustMemoized":[str(bins["rust"]),"--memoized"],
              "cpp":[str(bins["cpp"])],"cppAsm":[str(bins["asm"])]}
    count=differential(commands)
    print(json.dumps({"schema":"AP110-GO-1","observation":"SYNTHETIC","sourceSha":a.source_sha,
          "environment":platform.platform(),"binarySha256":{n:hashlib.sha256(v.read_bytes()).hexdigest() for n,v in bins.items()},
          "differentialCasesPerBackend":count,"reports":[benchmark(commands,*w,11) for w in WORKLOADS],
          "productionEnabled":False,"hostSpeedup":None,"serviceTransportVerified":False},sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
