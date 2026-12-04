"""Synthetic AP-115 ZIP compression comparison, includes file I/O and verified readback."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import random
import tempfile
import time
import zipfile
import zlib
from autopilot.bounded_documents import inspect_zip
from autopilot.native_compare import summarize

PROFILES={"stored":(zipfile.ZIP_STORED,None),"deflate1":(zipfile.ZIP_DEFLATED,1),
          "deflate6":(zipfile.ZIP_DEFLATED,6),"deflate9":(zipfile.ZIP_DEFLATED,9)}

def fixture(kind):
    if kind not in ("markdown","repository","binary"): raise ValueError("Unknown corpus")
    rng=random.Random(115)
    if kind=="markdown":
        return {f"course/unit-{i:03}.md":(f"# Unit {i}\n"+"Polish educational text and table\n"*256).encode()*4 for i in range(64)}
    if kind=="repository":
        return {f"src/module-{i:03}.py":(f"# Module {i}\n"+"def sample(x):\n    return x * 2\n"*64).encode() for i in range(512)}
    return {f"assets/{i:03}.bin":rng.randbytes(65536) for i in range(32)}

def benchmark(kind,repeats):
    if type(repeats) is not int or not 1<=repeats<=31:
        raise ValueError("Invalid sample budget")
    corpus=fixture(kind)
    expected={k:{"bytes":len(v),"sha256":hashlib.sha256(v).hexdigest()} for k,v in sorted(corpus.items())}
    samples={k:[] for k in PROFILES}
    sizes={}
    with tempfile.TemporaryDirectory(prefix="ap-doc-") as tmp:
        path=Path(tmp)/"fixture.zip"
        names=list(PROFILES)
        for rep in range(repeats):
            for name in names[rep%len(names):]+names[:rep%len(names)]:
                method,level=PROFILES[name]
                start=time.perf_counter_ns()
                with zipfile.ZipFile(path,"w",compression=method,compresslevel=level) as z:
                    for k,v in corpus.items():
                        info=zipfile.ZipInfo(k,date_time=(2020,1,1,0,0,0))
                        z.writestr(info,v,compress_type=method,compresslevel=level)
                raw=path.read_bytes()
                actual=inspect_zip(raw)
                elapsed=time.perf_counter_ns()-start
                if actual!=expected or elapsed<=0: raise RuntimeError("Archive roundtrip mismatch")
                if name in sizes and sizes[name]!=len(raw): raise RuntimeError("Non-deterministic size")
                sizes[name]=len(raw)
                samples[name].append(elapsed)
    total=sum(len(v) for v in corpus.values())
    return {"corpus":kind,"entries":len(corpus),"inputBytes":total,"equivalent":True,
            "fixtureSha256":hashlib.sha256(json.dumps(expected,sort_keys=True).encode()).hexdigest(),
            "profiles":{k:{"archiveBytes":sizes[k],"ratioToInput":sizes[k]/total,**summarize(v)} for k,v in samples.items()}}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-sha",required=True)
    p.add_argument("--repeats",type=int,default=11)
    a=p.parse_args()
    if len(a.source_sha)!=40 or any(c not in "0123456789abcdef" for c in a.source_sha) or not 11<=a.repeats<=31:
        raise ValueError("Pinned SHA and bounded samples required")
    print(json.dumps({"schema":"AP115-ZIP-1","observation":"SYNTHETIC","sourceSha":a.source_sha,
        "environment":platform.platform(),"pythonVersion":platform.python_version(),"zlibVersion":zlib.ZLIB_RUNTIME_VERSION,
        "timingScope":"compress, file write/read, bounded inventory and hashes; no fsync",
        "reports":[benchmark(k,a.repeats) for k in ("markdown","repository","binary")],
        "productionEnabled":False,"hostSpeedup":None},sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
