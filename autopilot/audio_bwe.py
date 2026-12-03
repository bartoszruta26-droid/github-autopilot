"""Experimental local BWE validation; never a proof of restored speech quality.

Only trusted local model assets are accepted. This module needs no ML runtime.
The initial waveform contract is deliberately narrow: mono PCM16 16->48 kHz.
"""
from array import array
import hashlib
import io
import math
import os
from pathlib import Path
import re
import stat
import sys
import wave

INPUT_RATE = 16000
OUTPUT_RATE = 48000
MAX_SECONDS = 120
MAX_MODEL_BYTES = 256 * 1024 * 1024
from autopilot.audio_bwe_hifigan import HIFI_RATES


def _read_regular(path, limit):
    p = Path(path)
    if p.is_symlink():
        raise ValueError('Symbolic links are not accepted')
    fd = os.open(p, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 1 <= before.st_size <= limit:
            raise ValueError('Expected a bounded nonempty regular file')
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if (len(raw) != before.st_size or len(raw) > limit or
            (before.st_size, before.st_mtime_ns, before.st_ctime_ns) !=
            (after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
        raise ValueError('File changed during read')
    return raw


def read_model(path, expected_sha256, *, authorized, max_bytes=MAX_MODEL_BYTES):
    """Return verified model bytes, not a path for a second unchecked read."""
    if authorized is not True:
        raise PermissionError('Local trusted model not authorized')
    if (Path(path).suffix.lower() != '.onnx' or not isinstance(expected_sha256, str)
            or not re.fullmatch(r'[a-f0-9]{64}', expected_sha256)
            or type(max_bytes) is not int or not 1 <= max_bytes <= MAX_MODEL_BYTES):
        raise ValueError('Expected pinned local ONNX model and bounded size')
    raw = _read_regular(path, max_bytes)
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError('Model digest mismatch')
    return raw


def read_pcm16(path, *, rate, max_seconds=MAX_SECONDS):
    """Return metadata and exact bounded PCM payload from a single snapshot."""
    if ((rate is not None and (type(rate) is not int or rate not in HIFI_RATES))
            or type(max_seconds) is not int or not 1 <= max_seconds <= MAX_SECONDS):
        raise ValueError('Invalid waveform contract or length bound')
    raw = _read_regular(path, (rate or OUTPUT_RATE) * max_seconds * 2 + 1024 * 1024)
    try:
        with wave.open(io.BytesIO(raw), 'rb') as w:
            count = w.getnframes()
            if rate is None:
                rate = w.getframerate()
                if rate not in HIFI_RATES:
                    raise ValueError('Unsupported native sample rate')
            if (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getcomptype()) != (1, 2, rate, 'NONE'):
                raise ValueError('Expected mono uncompressed PCM16 at requested rate')
            if not 1 <= count <= rate * max_seconds:
                raise ValueError('Waveform duration outside contract')
            data = w.readframes(count)
            if len(data) != count * 2:
                raise ValueError('Truncated PCM data')
    except (wave.Error, EOFError):
        raise ValueError('Invalid PCM WAV') from None
    samples = array('h')
    samples.frombytes(data)
    if sys.byteorder != 'little':
        samples.byteswap()
    peak = max(abs(x) for x in samples)
    rms = math.sqrt(sum(x*x for x in samples) / count)
    info = {'sha256': hashlib.sha256(raw).hexdigest(), 'sampleRate': rate,
            'frames': count, 'channels': 1, 'bitDepth': 16,
            'durationSeconds': count / rate, 'peak': peak / 32768,
            'rms': rms / 32768,
            'clippedSamples': sum(x in (-32768, 32767) for x in samples)}
    return info, data


def validate_extension(source, output, *, max_seconds=MAX_SECONDS, source_rate=INPUT_RATE):
    """Check duration, format, clipping and gross silence/gain regressions.

    This is a technical acceptance gate, not a listening or spectral test.
    """
    before, _ = read_pcm16(source, rate=source_rate, max_seconds=max_seconds)
    after, _ = read_pcm16(output, rate=OUTPUT_RATE, max_seconds=max_seconds)
    expected = (before['frames'] * OUTPUT_RATE + before['sampleRate'] - 1) // before['sampleRate']
    if after['frames'] != expected or after['clippedSamples']:
        raise ValueError('Output length or clipping violates contract')
    if before['rms'] > 0 and not before['rms'] * 0.01 <= after['rms'] <= before['rms'] * 4:
        raise ValueError('Output grossly changes input energy')
    if before['rms'] == 0 and after['rms'] != 0:
        raise ValueError('Silent input unexpectedly produced signal')
    return {'input': before, 'output': after, 'technicalChecksPassed': True,
            'qualityVerified': False}
