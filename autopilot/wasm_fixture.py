"""Generate bounded independent Python oracle corpus for Node WASM experiment."""
import hashlib
import json
from autopilot.native_compare import fixtures, WORKLOADS
from autopilot.native_identity import canonicalize_frame, MAGIC
from autopilot.native_identity_check import record

def expected(frame):
    try:
        return canonicalize_frame(frame).hex()
    except ValueError:
        return None

def main():
    cases=[{"input":f.hex(),"output":expected(f)} for f in fixtures()]
    workloads=[]
    for n,u,w in WORKLOADS:
        frame=MAGIC+b"".join(record(i%u,path=f"src/{i%u:05}-".encode()+b"x"*w) for i in range(n))
        workloads.append({"requests":n,"unique":u,"width":w,"input":frame.hex(),
                          "output":canonicalize_frame(frame).hex()})
    result={"schema":"AP117-ORACLE-1","cases":cases,"workloads":workloads}
    payload=json.dumps(result,sort_keys=True,separators=(",",":"))
    print(payload)

if __name__=="__main__":
    main()
