"""Bounded spectral diagnostics, not a perceptual quality or fidelity verdict."""

SUPPORTED_RATES = (8000, 12000, 16000, 22050, 24000, 32000, 44100, 48000)
RATE = 48000
MAX_FRAMES = 120 * RATE


def compare_waveforms(baseline, extended, *, source_rate):
    """Compare aligned, normalized mono 48 kHz arrays (e.g. SoXR vs BWE).

    Windowed spectral energy indicates added components, not their correctness.
    Caller must establish alignment and baseline provenance independently.
    """
    import numpy as np
    if type(source_rate) is not int or source_rate not in SUPPORTED_RATES:
        raise ValueError('Unsupported native sample rate')
    for x in (baseline, extended):
        if (not isinstance(x, np.ndarray) or x.ndim != 1 or x.dtype not in (np.float32,np.float64)
                or not 256 <= x.size <= MAX_FRAMES or not np.isfinite(x).all()
                or np.max(np.abs(x)) > 1):
            raise ValueError('Expected bounded normalized finite mono waveform')
    if baseline.shape != extended.shape:
        raise ValueError('Waveforms must be aligned with equal length')
    n = min(4096, 2 ** (baseline.size.bit_length()-1))
    window = np.hanning(n)
    hop = n // 2
    freq = np.fft.rfftfreq(n, 1/RATE)
    weights = np.ones(freq.size)
    weights[1:-1] = 2
    # Leave transition bins out of both comparisons.
    guard = max(200, 3 * RATE/n)
    low = freq <= min(source_rate/2-guard, 20000)
    lower = source_rate/2+guard
    high = (freq >= lower) & (freq <= 20000)
    totals = [0.,0.]
    high_energy = [0.,0.]
    low_ref = low_error = 0.
    frames = 0
    for start in range(0,baseline.size-n+1,hop):
        b = np.abs(np.fft.rfft(baseline[start:start+n]*window))
        e = np.abs(np.fft.rfft(extended[start:start+n]*window))
        for i,mag in enumerate((b,e)):
            power = mag**2 * weights
            totals[i] += float(power.sum())
            high_energy[i] += float(power[high].sum())
        low_ref += float((b[low]**2 * weights[low]).sum())
        low_error += float(((e[low]-b[low])**2 * weights[low]).sum())
        frames += 1
    high_report = None
    if high.any():
        fractions = [energy/total if total>0 else None for energy,total in zip(high_energy,totals)]
        high_report = {'lowerHz': lower, 'upperHz': 20000,
                       'baselineFraction': fractions[0], 'extendedFraction': fractions[1],
                       'fractionDelta': fractions[1]-fractions[0] if None not in fractions else None}
    return {'nativeSampleRate': source_rate, 'comparisonSampleRate': RATE,
            'windowFrames': n, 'windows': frames, 'analyzedFrames': (frames-1)*hop+n,
            'audibleHighBand': high_report,
            'lowBandRelativeMagnitudeError': (low_error/low_ref)**.5 if low_ref>0 else None,
            'qualityVerified': False}
