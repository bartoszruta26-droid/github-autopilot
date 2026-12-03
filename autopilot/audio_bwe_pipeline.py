"""Opt-in BWE stage for a private audio export workspace.

The caller supplies a trusted, deadline-bounded subprocess runner. The source
must already satisfy the 16 kHz waveform contract; do not downsample it here.
"""
import json
from pathlib import Path
import re
import sys

from autopilot.audio_bwe import INPUT_RATE, read_pcm16, validate_extension

from autopilot.audio_bwe_hifigan import HIFI_CONTRACT

CONTRACT = 'mono-pcm16-16000-to-48000-v1'
PROVIDERS = {'cpu': 'CPUExecutionProvider', 'cuda': 'CUDAExecutionProvider'}


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError('Duplicate BWE receipt key')
        out[key] = value
    return out


def _reject_constant(_):
    raise ValueError('Nonfinite BWE receipt value')


def validate_spec(spec):
    if not isinstance(spec, dict) or set(spec) not in ({'model', 'model_sha256', 'device', 'authorized'}, {'model', 'model_sha256', 'device', 'authorized', 'engine'}):
        raise ValueError('Expected explicit local BWE configuration')
    if spec['authorized'] is not True:
        raise PermissionError('Local BWE model execution not authorized')
    digest = spec['model_sha256']
    device = spec['device']
    if (not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest)
            or not isinstance(device, str) or device not in PROVIDERS):
        raise ValueError('Invalid model digest or execution device')
    model = Path(spec['model'])
    if model.suffix.lower() != '.onnx' or model.is_symlink() or not model.is_file():
        raise ValueError('Expected trusted local ONNX model')
    if spec.get('engine','waveform') not in ('waveform','hifiganbwe'):
        raise ValueError('Unknown BWE engine')
    return model, digest, device


def expand_for_export(source, stage, *, spec, run):
    """Return a verified temporary waveform and technical receipt, never quality proof."""
    model, digest, device = validate_spec(spec)
    source, stage = Path(source), Path(stage)
    if source.suffix.lower() != '.wav' or stage.is_symlink() or not stage.is_dir():
        raise ValueError('Expected contract WAV and private staging directory')
    engine = spec.get('engine','waveform')
    source_rate = None if engine == 'hifiganbwe' else INPUT_RATE
    before, _ = read_pcm16(source, rate=source_rate)
    dest = stage / 'bwe-expanded.wav'
    if dest.exists() or dest.is_symlink():
        raise FileExistsError('BWE staging output already exists')
    result = run([sys.executable, '-m', 'autopilot.audio_bwe_onnx',
                  '--source', str(source), '--output', str(dest), '--model', str(model),
                  '--model-sha256', digest, '--device', device, '--engine', engine, '--authorized'])
    if result.returncode != 0 or not isinstance(result.stdout, bytes) or len(result.stdout) > 65536:
        raise ValueError('Invalid BWE child result')
    try:
        receipt = json.loads(result.stdout, object_pairs_hook=_unique_pairs,
                             parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        raise ValueError('Invalid BWE child receipt') from None
    checked = validate_extension(source, dest, source_rate=source_rate)
    if checked['input'] != before or not isinstance(receipt, dict):
        raise ValueError('BWE source changed or invalid receipt')
    runtime = receipt.get('runtimeVersion')
    if not isinstance(runtime, str) or not re.fullmatch(r'[A-Za-z0-9._+\-]{1,80}', runtime):
        raise ValueError('Invalid BWE runtime version')
    expected = {**checked, 'modelSha256': digest, 'provider': PROVIDERS[device],
                'runtimeVersion': runtime, 'contract': HIFI_CONTRACT if engine == 'hifiganbwe' else CONTRACT}
    if (receipt != expected or receipt.get('qualityVerified') is not False
            or receipt.get('technicalChecksPassed') is not True):
        raise ValueError('BWE child receipt does not match local waveform evidence')
    return dest, expected
