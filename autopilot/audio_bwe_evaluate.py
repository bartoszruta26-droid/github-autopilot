"""Read-only spectral A/B diagnostics: native PCM -> SoXR VHQ vs extended PCM.

No network, inference, output publication or perceptual quality assertion.
The baseline is generated from the same bounded input snapshot that is hashed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from autopilot.audio_bwe import OUTPUT_RATE, read_pcm16
from autopilot.audio_bwe_metrics import compare_waveforms


def compare_pcm_files(source, extended, *, run):
    """Use a trusted bounded subprocess runner; compare equal sample positions.

    At most one terminal sample is dropped to reconcile rate rounding.
    Time/phase alignment and model provenance are not established by this test.
    """
    import numpy as np
    before, pcm = read_pcm16(source, rate=None)
    after, expanded = read_pcm16(extended, rate=OUTPUT_RATE)
    rate = before['sampleRate']
    expected = (before['frames']*OUTPUT_RATE+rate-1)//rate
    if after['frames'] != expected or expected < 256:
        raise ValueError('Expected matching bounded duration')
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise RuntimeError('FFmpeg with SoXR unavailable')
    result = run([ffmpeg,'-hide_banner','-loglevel','error','-nostdin',
                  '-protocol_whitelist','pipe','-f','s16le','-ar',str(rate),'-ac','1',
                  '-i','pipe:0','-af','aresample=48000:resampler=soxr:precision=28',
                  '-c:a','pcm_f32le','-f','f32le','pipe:1'], input=pcm)
    raw = result.stdout
    if (result.returncode != 0 or not isinstance(raw,bytes) or len(raw)%4
            or abs(len(raw)//4-expected)>1 or len(raw)//4<256):
        raise ValueError('Unexpected SoXR baseline length or status')
    baseline = np.frombuffer(raw,dtype='<f4')
    target = np.frombuffer(expanded,dtype='<i2').astype(np.float32)/np.float32(32768)
    count = min(baseline.size,target.size)
    spectral = compare_waveforms(baseline[:count],target[:count],source_rate=rate)
    return {'source':before,'extended':after,
            'baseline':{'method':'soxr-vhq-f32le-48000-v1','precision':28,
                        'sampleRate':OUTPUT_RATE,'frames':int(baseline.size),
                        'pcmSha256':hashlib.sha256(raw).hexdigest()},
            'alignment':{'baselineFrames':int(baseline.size),'extendedFrames':int(target.size),
                         'comparedFrames':int(count),'perceptualAlignmentVerified':False},
            'spectral':spectral,'qualityVerified':False}


def main(argv=None):
    from autopilot.audio_export import _deadline, _remaining, _run
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True,type=Path)
    parser.add_argument('--extended',required=True,type=Path)
    parser.add_argument('--budget-seconds',type=int,default=300)
    args=parser.parse_args(argv)
    try:
        deadline=_deadline(args.budget_seconds)
        report=compare_pcm_files(args.source,args.extended,
                                 run=lambda cmd,**kw:_run(cmd,deadline=deadline,**kw))
        _remaining(deadline)
    except Exception:
        parser.exit(1,'Local BWE comparison failed or unavailable. No quality assertion.\n')
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
