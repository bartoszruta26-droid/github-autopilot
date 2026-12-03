"""Experimental waveform ONNX adapter; only use explicitly trusted models.

The graph must implement the declared 16->48 kHz mono waveform contract.
Neither compatibility with public models nor perceptual quality is inferred.
Run in a bounded child process for a hard inference timeout; this is not a sandbox.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile
import wave
from autopilot.audio_bwe_hifigan import HIFI_CONTRACT, infer_hifigan

from autopilot.audio_bwe import (INPUT_RATE, OUTPUT_RATE, read_model, read_pcm16,
                                validate_extension)


def _tensor(meta):
    return (meta.type == 'tensor(float)' and isinstance(meta.shape, (list, tuple))
            and len(meta.shape) == 3 and all(type(x) is int and x == 1 for x in meta.shape[:2]))


def run_onnx(source, output, model, model_sha256, *, authorized, device='cpu', engine='waveform'):
    """Use a local ONNX graph with one float32 input and one float32 output.

    Shape [1,1,T] -> [1,1,3*T]. No download, fallback, clipping or overwrite.
    Caller must review the model and license and authorize the private output.
    """
    if authorized is not True:
        raise PermissionError('Trusted local model and output not authorized')
    if device not in ('cpu', 'cuda'):
        raise ValueError('Expected cpu or cuda')
    dest = Path(output)
    if dest.suffix.lower() != '.wav' or not dest.parent.is_dir() or dest.parent.is_symlink():
        raise ValueError('Expected WAV in an existing private directory')
    if dest.exists() or dest.is_symlink():
        raise FileExistsError('BWE output already exists')
    if engine not in ('waveform','hifiganbwe'):
        raise ValueError('Unknown BWE engine')
    source_rate = INPUT_RATE if engine == 'waveform' else None
    before, pcm = read_pcm16(source, rate=source_rate)
    raw_model = read_model(model, model_sha256, authorized=True)
    try:
        import numpy as np
        import onnxruntime as ort
    except ImportError:
        raise RuntimeError('Optional BWE runtime is unavailable; no fallback') from None
    provider = 'CPUExecutionProvider' if device == 'cpu' else 'CUDAExecutionProvider'
    if provider not in ort.get_available_providers():
        raise RuntimeError('Requested ONNX provider unavailable')
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    if device == 'cuda':
        opts.add_session_config_entry('session.disable_cpu_ep_fallback', '1')
    session = ort.InferenceSession(raw_model, sess_options=opts, providers=[provider],
                                   enable_fallback=False)
    session.disable_fallback()
    if session.get_providers()[:1] != [provider]:
        raise RuntimeError('Unexpected ONNX provider')
    inputs, outputs = session.get_inputs(), session.get_outputs()
    data = np.frombuffer(pcm,dtype='<i2').astype(np.float32) / np.float32(32768)
    if engine == 'hifiganbwe':
        y = infer_hifigan(session,data,before['sampleRate'])
    else:
        if len(inputs) != 1 or len(outputs) != 1 or not _tensor(inputs[0]) or not _tensor(outputs[0]):
            raise ValueError('Model does not implement waveform tensor contract')
        result = session.run([outputs[0].name], {inputs[0].name:data.reshape(1,1,-1)})
        if len(result) != 1 or not isinstance(result[0], np.ndarray):
            raise ValueError('Expected one waveform result')
        y = result[0]
    expected = (before['frames'] * OUTPUT_RATE + before['sampleRate'] - 1) // before['sampleRate']
    if (y.dtype != np.float32 or y.shape != (1,1,expected)
            or not np.isfinite(y).all() or np.max(np.abs(y)) >= 32766.5/32768):
        raise ValueError('Invalid output shape, dtype, nonfinite value or clipping')
    pcm_out = np.rint(y * np.float32(32768)).astype('<i2').tobytes()
    with tempfile.TemporaryDirectory(prefix='.bwe-', dir=dest.parent) as tmp:
        staged = Path(tmp)/'output.wav'
        with wave.open(str(staged),'wb') as w:
            w.setparams((1,2,OUTPUT_RATE,0,'NONE','not compressed'))
            w.writeframes(pcm_out)
        checked = validate_extension(source, staged, source_rate=source_rate)
        if checked['input']['sha256'] != before['sha256']:
            raise ValueError('Source changed during inference')
        if os.name == 'posix':
            staged.chmod(0o600)
        os.link(staged,dest)
    return {**checked,'modelSha256':model_sha256,'provider':provider,
            'runtimeVersion':ort.__version__,'contract':HIFI_CONTRACT if engine == 'hifiganbwe' else 'mono-pcm16-16000-to-48000-v1'}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--model',required=True,type=Path)
    parser.add_argument('--model-sha256',required=True)
    parser.add_argument('--device',choices=('cpu','cuda'),default='cpu')
    parser.add_argument('--engine',choices=('waveform','hifiganbwe'),default='waveform')
    parser.add_argument('--authorized',action='store_true')
    args=parser.parse_args(argv)
    try:
        result=run_onnx(args.source,args.output,args.model,args.model_sha256,
                        authorized=args.authorized,device=args.device,engine=args.engine)
    except Exception:
        parser.exit(1,'Local BWE failed or unavailable; reconcile output. No automatic fallback.\n')
    print(json.dumps(result,indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
