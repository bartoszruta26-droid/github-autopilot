"""AP-116 controlled FFmpeg resampling experiment; no learned BWE or quality claim."""
import argparse
from array import array
import hashlib
import json
import math
import platform
import shutil
import subprocess
import sys
import time

from autopilot.native_compare import summarize

PROFILES={"swr":"resampler=swr","soxr20":"resampler=soxr:precision=20",
          "soxr28":"resampler=soxr:precision=28","soxr33":"resampler=soxr:precision=33"}
WORKLOADS={
    "upsample96":(16000,96000,((1000,.3),(6000,.2)),(1000,6000,10000,15000)),
    "upsample192":(44100,192000,((1000,.3),(18000,.2)),(1000,18000,26100,43100)),
    "upsample320":(44100,320000,((1000,.3),(18000,.2)),(1000,18000,26100,43100)),
    "downsample16":(48000,16000,((1000,.3),(12000,.2)),(1000,4000)),
}
RATES={16000,44100,48000,96000,192000,320000}

def encode(samples):
    result=array("f",samples)
    if sys.byteorder!="little": result.byteswap()
    return result.tobytes()

def fixture(name):
    if name not in WORKLOADS: raise ValueError("Invalid fixture")
    src,dst,tones,freqs=WORKLOADS[name]
    return encode(array("f",(sum(a*math.sin(2*math.pi*f*i/src) for f,a in tones)
                             for i in range(src)))),src,dst,freqs

def analyze(raw,rate,seconds,freqs):
    if (type(raw) is not bytes or type(rate) is not int or rate not in RATES
            or type(seconds) is not int or seconds!=1 or len(raw)!=rate*seconds*4
            or type(freqs) not in (tuple,list) or not 1<=len(freqs)<=32
            or any(type(f) is not int or not 0<f<rate/2 for f in freqs)
            or len(set(freqs))!=len(freqs)):
        raise ValueError("Invalid audio contract")
    samples=array("f");samples.frombytes(raw)
    if sys.byteorder!="little": samples.byteswap()
    if any(not math.isfinite(x) or abs(x)>=1 for x in samples):
        raise ValueError("Invalid or clipped audio")
    trim=rate//10
    center=samples[trim:len(samples)-trim]
    amps={}
    # Central 0.8 seconds: all selected integer frequencies complete whole cycles.
    for f in freqs:
        step=2*math.pi*f/rate
        re=sum(x*math.cos(step*i) for i,x in enumerate(center))
        im=sum(x*math.sin(step*i) for i,x in enumerate(center))
        amps[str(f)]=2*math.hypot(re,im)/len(center)
    return {"frames":len(samples),"sampleRate":rate,"channels":1,
            "encoding":"float32le","peak":max(map(abs,samples)),"amplitudes":amps,
            "analysisWindowFrames":len(center),"sha256":hashlib.sha256(raw).hexdigest(),
            "listeningQualityVerified":False,"bandwidthRestorationVerified":False}

def spectral_contract(name,spectral,*,strict=False):
    """Distinguish gross and historical strict synthetic tone gates."""
    if type(strict) is not bool or name not in WORKLOADS or not isinstance(spectral,dict):
        raise ValueError("Invalid spectral fixture")
    src,dst,tones,freqs=WORKLOADS[name]
    amps=spectral.get("amplitudes")
    if (type(spectral.get("sampleRate")) is not int or spectral["sampleRate"]!=dst
            or not isinstance(amps,dict)
            or set(amps)!={str(f) for f in freqs}
            or any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=2 for v in amps.values())):
        raise ValueError("Invalid spectral evidence")
    expected={f:a for f,a in tones if f<dst/2}
    for f,amp in expected.items():
        tolerance=.015 if f==1000 else .035
        if abs(amps[str(f)]-amp)>tolerance:
            raise RuntimeError("Gross passband regression")
    for f in set(freqs)-set(expected):
        if amps[str(f)]>.025:
            raise RuntimeError("Gross image or alias regression")
    images=set(freqs)-set(expected)
    strict_passband=all(abs(amps[str(f)]-amp)<=.015 for f,amp in expected.items())
    strict_images=all(amps[str(f)]<=.005 for f in images)
    strict_pass=strict_passband and strict_images
    if strict and not strict_pass:
        raise RuntimeError("Strict synthetic spectral regression")
    return {"passbandFrequencies":sorted(expected),
            "imageOrAliasFrequencies":sorted(images),
            "imageOrAliasMaxAmplitude":.025,"grossSpectralChecksPassed":True,
            "strictPassbandTolerance":.015,"strictImageOrAliasMaxAmplitude":.005,
            "strictPassbandPassed":strict_passband,"strictImageOrAliasPassed":strict_images,
            "strictSpectralChecksPassed":strict_pass}


def benchmark(ffmpeg,name,repeats):
    if type(repeats) is not int or not 1<=repeats<=31:
        raise ValueError("Invalid sample budget")
    raw,src,dst,freqs=fixture(name)
    timings={p:[] for p in PROFILES}
    outputs={}
    names=list(PROFILES)
    for rep in range(repeats):
        for p in names[rep%len(names):]+names[:rep%len(names)]:
            cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-f","f32le","-ar",str(src),
                 "-ac","1","-i","pipe:0","-af",f"aresample={dst}:{PROFILES[p]}",
                 "-ac","1","-f","f32le","pipe:1"]
            start=time.perf_counter_ns()
            r=subprocess.run(cmd,input=raw,capture_output=True,timeout=15,check=True)
            ns=time.perf_counter_ns()-start
            if ns<=0 or len(r.stdout)!=dst*4: raise RuntimeError("Unexpected output contract")
            digest=hashlib.sha256(r.stdout).hexdigest()
            if p not in outputs:
                outputs[p]=analyze(r.stdout,dst,1,freqs)
                outputs[p]["contract"]=spectral_contract(name,outputs[p],strict=True)
            elif digest!=outputs[p]["sha256"]: raise RuntimeError("Non-deterministic PCM")
            timings[p].append(ns)
    return {"workload":name,"inputRate":src,"outputRate":dst,"durationSeconds":1,
            "inputSha256":hashlib.sha256(raw).hexdigest(),
            "profiles":{p:{"timings":summarize(timings[p]),"spectral":outputs[p]} for p in names}}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-sha",required=True)
    parser.add_argument("--repeats",type=int,default=11)
    a=parser.parse_args()
    if len(a.source_sha)!=40 or any(c not in "0123456789abcdef" for c in a.source_sha) or not 11<=a.repeats<=31:
        raise ValueError("Pinned SHA and bounded samples required")
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg unavailable")
    version=subprocess.run([ffmpeg,"-version"],capture_output=True,check=True,timeout=10).stdout.decode().splitlines()[0]
    print(json.dumps({"schema":"AP116-RESAMPLE-1","observation":"SYNTHETIC",
        "sourceSha":a.source_sha,"environment":platform.platform(),"ffmpegVersion":version,
        "timingScope":"process startup, PCM pipe transfer, conversion, output; spectral analysis excluded",
        "reports":[benchmark(ffmpeg,name,a.repeats) for name in WORKLOADS],
        "productionEnabled":False,"hostSpeedup":None,"qualityVerified":False},
        sort_keys=True,allow_nan=False))

if __name__=="__main__":
    main()
