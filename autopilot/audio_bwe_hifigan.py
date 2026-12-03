"""HiFi-GAN+ WaveNet graph adapter (48 kHz -> 48 kHz).

Model contract and Kaiser frontend based on audiosronnx, Apache-2.0:
https://github.com/TigreGotico/audiosronnx/tree/19bcaa67e7bc47c205abfa0eed96f1a0e255d01a
Copyright 2026 TigreGóticoLda (upstream); adapted for bounded block processing.
See the upstream license and model release before use. No bundled weights.
"""
import math

HIFI_CONTRACT = 'hifiganbwe-wavenet-48000-v1'
HIFI_RATES = (8000, 12000, 16000, 22050, 24000, 32000, 44100, 48000)
PAD = 6560
BLOCK = 48000
MODEL_REPO = 'AudioSRonnx/hifiganbwe'
MODEL_REVISION = 'd617931bce0671703b0ac0fbe14cf37d243e5f8c'
MODEL_FILENAME = 'hifiganbwe_wavenet.onnx'


def kaiser_48k(x, rate):
    """Match the model's training frontend; avoid generic downsampling."""
    import numpy as np
    if (type(rate) is not int or rate not in HIFI_RATES or not isinstance(x, np.ndarray)
            or x.ndim != 1 or x.dtype != np.float32 or not x.size
            or x.size > rate * 120 or not np.isfinite(x).all()):
        raise ValueError('Unsupported HiFi-GAN input')
    if rate == 48000:
        return x
    g = math.gcd(rate, 48000)
    src, dst = rate // g, 48000 // g
    base = src * 0.945
    width = math.ceil(16 * src / base)
    positions = np.arange(-width, width + src, dtype=np.float64) / src
    phases = np.arange(dst, dtype=np.float64) / dst
    t = np.clip((positions[None,:] - phases[:,None]) * base, -16, 16)
    beta = 14.769656459379492
    kernel = (np.sinc(t) * np.i0(beta * np.sqrt(1-(t/16)**2)) /
              np.i0(beta) * base / src).astype(np.float32)
    padded = np.pad(x, (width, width + src))
    windows = np.lib.stride_tricks.sliding_window_view(padded, kernel.shape[1])[::src]
    count = (len(x)*dst + src-1)//src
    out = np.empty(len(windows)*dst, dtype=np.float32)
    # Bound temporary matrix size, even for long recordings.
    for i in range(0,len(windows),2048):
        batch = windows[i:i+2048] @ kernel.T
        out[i*dst:(i+len(batch))*dst] = batch.reshape(-1)
    return np.ascontiguousarray(out[:count])


def infer_hifigan(session, x, rate):
    """Run fixed-context blocks; retain only the central non-overlap region."""
    import numpy as np
    up = kaiser_48k(x,rate)
    inputs, outputs = session.get_inputs(), session.get_outputs()
    def compatible(meta):
        shape = meta.shape
        return (meta.type == 'tensor(float)' and isinstance(shape,(list,tuple))
                and len(shape)==3 and shape[0] in (1,'batch',None)
                and shape[1]==1 and (shape[2] is None or isinstance(shape[2],str)))
    if (len(inputs)!=1 or len(outputs)!=1 or inputs[0].name!='audio'
            or outputs[0].name!='wavenet_out'
            or not compatible(inputs[0]) or not compatible(outputs[0])):
        raise ValueError('Unexpected HiFi-GAN WaveNet graph signature')
    padded = np.pad(up,(PAD,PAD))
    out = np.empty(up.size,dtype=np.float32)
    for start in range(0,up.size,BLOCK):
        end=min(start+BLOCK,up.size)
        data=np.ascontiguousarray(padded[start:end+2*PAD][None,None,:])
        result=session.run(['wavenet_out'],{'audio':data})
        if (len(result)!=1 or not isinstance(result[0],np.ndarray)
                or result[0].dtype!=np.float32 or result[0].shape!=data.shape
                or not np.isfinite(result[0]).all()):
            raise ValueError('Invalid HiFi-GAN output')
        out[start:end]=np.tanh(result[0][0,0,PAD:PAD+end-start])
    return out.reshape(1,1,-1)
