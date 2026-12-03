"""Reference-based signal comparison, not a perceptual quality certificate.

The authorized caller supplies a clean, time-aligned reference, the narrow
input, a verified resampling baseline and the candidate. No network or model
execution. Metrics are phase-sensitive and do not infer intelligibility.
"""
import argparse
import json
from autopilot.audio_bwe import read_pcm16, OUTPUT_RATE

WINDOW = 2048
HOP = 1024


def compare_waveforms(source, reference, baseline, candidate, *, aligned, authorized):
    if authorized is not True:
        raise PermissionError("Audio benchmark not authorized")
    if aligned is not True:
        raise ValueError("Independently confirmed time alignment required")
    source_info, _ = read_pcm16(source, rate=None)
    rate = source_info["sampleRate"]
    if rate >= OUTPUT_RATE:
        raise ValueError("Narrow input must have a lower sampling rate")
    rows = {name:read_pcm16(path, rate=OUTPUT_RATE) for name,path in (
        ("reference",reference),("baseline",baseline),("candidate",candidate))}
    n = (source_info["frames"]*OUTPUT_RATE+rate-1)//rate
    if n < WINDOW or any(info["frames"]!=n for info,pcm in rows.values()):
        raise ValueError("Equal aligned lengths and at least one full frame required")
    try:
        import numpy as np
    except ImportError:
        raise RuntimeError("Optional NumPy benchmark unavailable") from None
    samples = {k:np.frombuffer(pcm,dtype="<i2").astype(np.float64)/32768
               for k,(info,pcm) in rows.items()}
    ref = samples["reference"]
    window = np.hanning(WINDOW)
    mask = np.fft.rfftfreq(WINDOW,1/OUTPUT_RATE)>rate/2
    energy = {"full":0.0,"high":0.0}
    errors = {k:{"full":0.0,"high":0.0} for k in ("baseline","candidate")}
    frames=0
    # Cover the end without padding or duplicating a complete final frame.
    starts=list(range(0,n-WINDOW+1,HOP))
    if starts[-1]!=n-WINDOW:
        starts.append(n-WINDOW)
    for start in starts:
        stop=start+WINDOW
        r=np.fft.rfft(ref[start:stop]*window)
        ref_power=np.abs(r)**2
        energy["full"]+=float(ref_power.sum())
        energy["high"]+=float(ref_power[mask].sum())
        for name in errors:
            d=np.fft.rfft(samples[name][start:stop]*window)-r
            power=np.abs(d)**2
            errors[name]["full"]+=float(power.sum())
            errors[name]["high"]+=float(power[mask].sum())
        frames+=1
    # Suppress undefined or negligible-reference-band ratios.
    high_present=energy["high"]>max(1e-12,energy["full"]*1e-8)
    full_present=energy["full"]>1e-12
    metrics={}
    for name in errors:
        d=samples[name]-ref
        metrics[name]=dict(rmse=float(np.sqrt(np.mean(d*d))),
            fullBandRelativeError=errors[name]["full"]/energy["full"] if full_present else None,
            highBandRelativeError=errors[name]["high"]/energy["high"] if high_present else None)
    delta={k:(metrics["candidate"][k]-metrics["baseline"][k]
              if metrics["candidate"][k] is not None and metrics["baseline"][k] is not None else None)
           for k in metrics["baseline"]}
    return dict(source=source_info,inputs={k:info for k,(info,pcm) in rows.items()},
                window=WINDOW,hop=HOP,framesAnalyzed=frames,
                highBandAboveHz=rate/2,referenceHighBandFraction=(
                    energy["high"]/energy["full"] if full_present else None),
                metrics=metrics,deltaCandidateMinusBaseline=delta,
                metricDirection="lower_is_closer_to_aligned_reference",
                baselineMethodVerified=False,perceptualQualityVerified=False,
                trainedModelVerified=False)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source","reference","baseline","candidate"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--aligned",action="store_true")
    p.add_argument("--authorized",action="store_true")
    a=p.parse_args(argv)
    print(json.dumps(compare_waveforms(a.source,a.reference,a.baseline,a.candidate,
                                     aligned=a.aligned,authorized=a.authorized),
                     indent=2,allow_nan=False))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
