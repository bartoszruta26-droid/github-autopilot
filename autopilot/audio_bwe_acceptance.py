"""Local HiFi-GAN technical acceptance, not trained-model quality certification.

Only explicitly authorized local weights and WAV input are accepted. All
generated audio is temporary. No downloads, network transfer or publication.
"""
import argparse
import json
from pathlib import Path
import tempfile

from autopilot.audio_bwe_evaluate import compare_pcm_files
from autopilot.audio_bwe_pipeline import expand_for_export, validate_spec
from autopilot.audio_bwe_hifigan import HIFI_CONTRACT
from autopilot.audio_export import (DEFAULT_BITS, DEFAULT_RATE, _deadline,
                                    _remaining, _run, _import_audio)
from autopilot.audio_recovery import _verify_imported_export


def accept_hifigan(source, model, model_sha256, *, authorized, device='cpu',
                    budget_seconds=300):
    """Infer once, compare with SoXR, and verify a temporary MP3 and its hashes.

    A passing result means only that the supplied graph and this input passed
    technical checks. It does not identify a graph as the upstream trained
    model, establish perceptual quality, or authorize distribution of weights.
    """
    deadline = _deadline(budget_seconds)
    spec = {'model':model, 'model_sha256':model_sha256, 'device':device,
            'authorized':authorized, 'engine':'hifiganbwe'}
    validate_spec(spec)
    source = Path(source)

    def run(args, **kw):
        return _run(args, deadline=deadline, **kw)

    with tempfile.TemporaryDirectory(prefix='autopilot-hifigan-check-') as tmp:
        stage = Path(tmp)
        _remaining(deadline)
        expanded, evidence = expand_for_export(source, stage, spec=spec, run=run)
        diagnostics = compare_pcm_files(source, expanded, run=run)
        if (evidence['contract'] != HIFI_CONTRACT
                or evidence['modelSha256'] != model_sha256
                or evidence.get('qualityVerified') is not False
                or evidence.get('technicalChecksPassed') is not True
                or diagnostics['source'] != evidence['input']
                or diagnostics['extended'] != evidence['output']
                or diagnostics.get('qualityVerified') is not False):
            raise ValueError('Acceptance evidence is not linked to the same waveform')
        _remaining(deadline)
        encoding = stage / 'encoding'
        manifest = _import_audio(expanded, encoding, 'probe', formats=('mp3',),
                                 bits=DEFAULT_BITS, rate=DEFAULT_RATE, deadline=deadline)
        verified = _verify_imported_export(encoding, 'probe',
                        source_sha256=evidence['output']['sha256'], formats=('mp3',),
                        bits=DEFAULT_BITS, rate=DEFAULT_RATE, deadline=deadline)
        if manifest != verified:
            raise ValueError('Temporary MP3 verification mismatch')
        result = {'status':'TECHNICAL_CHECKS_PASSED', 'bwe':evidence,
                  'diagnostics':diagnostics, 'temporaryEncoding':verified,
                  'artifactRetained':False, 'qualityVerified':False,
                  'trainedModelIdentityVerified':False}
    _remaining(deadline)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True,type=Path)
    parser.add_argument('--model',required=True,type=Path)
    parser.add_argument('--model-sha256',required=True)
    parser.add_argument('--device',choices=('cpu','cuda'),default='cpu')
    parser.add_argument('--authorized',action='store_true')
    parser.add_argument('--budget-seconds',type=int,default=300)
    args=parser.parse_args(argv)
    try:
        report=accept_hifigan(args.source,args.model,args.model_sha256,
                              authorized=args.authorized,device=args.device,
                              budget_seconds=args.budget_seconds)
        print(json.dumps(report,indent=2,allow_nan=False))
    except Exception:
        parser.exit(1,'Local HiFi-GAN technical acceptance failed or unavailable.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
