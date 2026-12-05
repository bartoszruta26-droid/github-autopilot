"""AP-111 local build receipts and partial SPDX inventory, not release authorization."""
import argparse
import hashlib
import json
import os
import stat
from pathlib import Path
import platform
import re
import subprocess
import tempfile

MAX_BINARY=64*1024*1024
MAX_METADATA=1024*1024
MAX_LICENSE=128*1024
ARTIFACTS=("rust-cli","rust.so","cpp.so","optimized.so")

def needed_sonames(text):
    names=set()
    for line in text.splitlines():
        if "(NEEDED)" not in line: continue
        m=re.search(r"\(NEEDED\)\s+Shared library:\s+\[([A-Za-z0-9_.+-]+)\]\s*$",line)
        if not m: raise ValueError("Unrecognized ELF NEEDED entry")
        names.add(m.group(1))
    return sorted(names)

def _identity(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def _digest(path, *, max_bytes=MAX_BINARY, collect=False):
    """Hash a bounded, stable regular-file snapshot; reject observed mutation."""
    if type(max_bytes) is not int or not 1<=max_bytes<=MAX_BINARY:
        raise ValueError("Invalid artifact byte budget")
    p=Path(path)
    try:
        initial=p.lstat()
        if not stat.S_ISREG(initial.st_mode) or not 1<=initial.st_size<=max_bytes:
            raise ValueError("Expected bounded regular build artifact")
        if not hasattr(os,"O_NOFOLLOW") or not hasattr(os,"O_NONBLOCK"):
            raise ValueError("Safe artifact descriptor flags unavailable")
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            before=os.fstat(fd)
            if _identity(initial)!=_identity(before):
                raise ValueError("Build artifact changed before hashing")
            digest=hashlib.sha256()
            remaining=before.st_size
            parts=[] if collect else None
            while remaining:
                chunk=os.read(fd,min(remaining,1024*1024))
                if not chunk:
                    raise ValueError("Build artifact truncated during hashing")
                digest.update(chunk)
                if parts is not None:
                    parts.append(chunk)
                remaining-=len(chunk)
            if os.read(fd,1) or _identity(before)!=_identity(os.fstat(fd)) or _identity(before)!=_identity(p.lstat()):
                raise ValueError("Build artifact changed during hashing")
            result={"sha256":digest.hexdigest(),"bytes":before.st_size}
            return (result,b"".join(parts)) if parts is not None else result
        finally:
            os.close(fd)
    except OSError as exc:
        raise ValueError("Unable to read stable build artifact") from exc

def compare_pair(a,b):
    x,y=_digest(a),_digest(b)
    return {"buildA":x,"buildB":y,"identical":x==y}

def inspect_pair(a,b):
    """Tie ELF dependency inspection to the exact hashed primary bytes.

    readelf sees a private snapshot, never the mutable original path. This
    records the primary artifact only, not transitive library resolution.
    """
    primary,raw=_digest(a,collect=True)
    secondary=_digest(b)
    with tempfile.TemporaryDirectory(prefix="ap-build-") as directory:
        snapshot=Path(directory)/"artifact.elf"
        with snapshot.open("xb") as stream:
            stream.write(raw)
        snapshot.chmod(0o400)
        del raw
        result=subprocess.run(["readelf","-d",str(snapshot)],capture_output=True,check=True,
                              text=True,timeout=10,env={"LC_ALL":"C","PATH":"/usr/bin:/bin"})
        needed=needed_sonames(result.stdout)
        if _digest(snapshot)!=primary:
            raise ValueError("Inspected ELF snapshot changed")
    return {"buildA":primary,"buildB":secondary,"identical":primary==secondary,
            "directElfNeeded":needed}


def _unique_pairs(pairs):
    out={}
    for key,value in pairs:
        if key in out:
            raise ValueError("Duplicate Cargo metadata key")
        out[key]=value
    return out


def _invalid_constant(value):
    raise ValueError("Nonfinite Cargo metadata constant")


def read_cargo_package(path):
    _,raw=_digest(path,max_bytes=MAX_METADATA,collect=True)
    metadata=json.loads(raw,object_pairs_hook=_unique_pairs,parse_constant=_invalid_constant)
    if not isinstance(metadata,dict):
        raise ValueError("Invalid Cargo metadata")
    packages=metadata.get("packages")
    if not isinstance(packages,list) or len(packages)!=1:
        raise ValueError("Unexpected Cargo dependency graph")
    package=packages[0]
    if (not isinstance(package,dict) or package.get("name")!="autopilot-native-identity"
            or package.get("dependencies")!=[] or not isinstance(package.get("version"),str)
            or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.+-]+)?",package["version"])):
        raise ValueError("Unexpected Cargo dependency graph")
    return package


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--a",required=True,type=Path)
    parser.add_argument("--b",required=True,type=Path)
    parser.add_argument("--cargo-metadata",required=True,type=Path)
    parser.add_argument("--license",required=True,type=Path)
    parser.add_argument("--spdx",required=True,type=Path)
    a=parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}",a.source_sha):
        raise ValueError("Pinned SHA required")
    package=read_cargo_package(a.cargo_metadata)
    license_sha=_digest(a.license,max_bytes=MAX_LICENSE)["sha256"]
    reports=[]
    spdx_packages=[]
    relationships=[]
    dependencies=set()
    for index,name in enumerate(ARTIFACTS):
        path=a.a/name
        pair=inspect_pair(path,a.b/name)
        needed=pair["directElfNeeded"]
        dependencies.update(needed)
        ref=f"SPDXRef-Artifact-{index}"
        spdx_packages.append({"SPDXID":ref,"name":name,"downloadLocation":"NOASSERTION","filesAnalyzed":False,
            "licenseConcluded":"NOASSERTION","licenseDeclared":"NOASSERTION","copyrightText":"NOASSERTION",
            "checksums":[{"algorithm":"SHA256","checksumValue":pair["buildA"]["sha256"]}],
            "comment":"Local experimental binary; source repo LICENSE is Apache-2.0; linked component licenses not fully audited."})
        relationships.append({"spdxElementId":"SPDXRef-DOCUMENT","relationshipType":"DESCRIBES","relatedSpdxElement":ref})
        for dep in needed:
            dep_id="SPDXRef-SONAME-"+hashlib.sha256(dep.encode()).hexdigest()[:20]
            relationships.append({"spdxElementId":ref,"relationshipType":"DEPENDS_ON","relatedSpdxElement":dep_id})
        reports.append({"name":name,**pair})
    for dep in sorted(dependencies):
        spdx_packages.append({"SPDXID":"SPDXRef-SONAME-"+hashlib.sha256(dep.encode()).hexdigest()[:20],
            "name":dep,"downloadLocation":"NOASSERTION","filesAnalyzed":False,
            "licenseConcluded":"NOASSERTION","licenseDeclared":"NOASSERTION","copyrightText":"NOASSERTION",
            "comment":"Direct ELF SONAME only; version and transitive dependencies not resolved."})
    import datetime
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    spdx={"spdxVersion":"SPDX-2.3","dataLicense":"CC0-1.0","SPDXID":"SPDXRef-DOCUMENT",
        "name":"AutoPilot experimental native binary inventory",
        "documentNamespace":f"https://github.com/bartoszruta26-droid/github-autopilot/spdx/{a.source_sha}/{platform.machine()}/{hashlib.sha256(stamp.encode()).hexdigest()[:12]}",
        "creationInfo":{"created":stamp,"creators":["Tool: autopilot-native-build-evidence"]},
        "documentDescribes":[f"SPDXRef-Artifact-{i}" for i in range(len(ARTIFACTS))],
        "packages":spdx_packages,"relationships":relationships,
        "comment":"PARTIAL inventory: direct dynamic SONAMEs and binary digests; not a complete SBOM or license clearance."}
    a.spdx.write_text(json.dumps(spdx,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"schema":"AP111-BUILD-1","sourceSha":a.source_sha,"architecture":platform.machine(),
        "environment":platform.platform(),"sourceLicenseSha256":license_sha,
        "cargoPackage":package["name"],"cargoVersion":package["version"],"cargoExternalDependencies":0,
        "reports":reports,"sameRunnerByteIdentical":all(x["identical"] for x in reports),
        "spdxInventorySha256":hashlib.sha256(a.spdx.read_bytes()).hexdigest(),
        "completeSbom":False,"licenseClearance":False,"crossRunnerReproducibilityVerified":False,
        "productionEnabled":False},sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
