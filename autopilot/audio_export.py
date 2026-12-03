"""Optional offline TTS/export runner. Requires eSpeak and FFmpeg on the host.

Not a ChatGPT Read Aloud API. No network, model downloads, publication or
automatic installation. Use a user-authorized output directory.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

FORMATS = ("wav", "mp3", "aac", "flac")
PCM = {8: "pcm_u8", 16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_s32le", 64: "pcm_f64le"}
RATES = (22050, 44100, 96000, 192000, 320000)
DEFAULT_BITS = 24
DEFAULT_RATE = 96000


def audio_profile(fmt, *, bits=DEFAULT_BITS, rate=DEFAULT_RATE):
    """Report actual target format; compressed formats do not have PCM bit depth."""
    if fmt not in FORMATS or type(bits) is not int or bits not in PCM or type(rate) is not int or rate not in RATES:
        raise ValueError("Unsupported audio profile")
    if fmt == "wav":
        return {"codec": PCM[bits], "sampleRate": rate, "bitDepth": bits}
    if fmt == "flac":
        return {"codec": "flac", "sampleRate": rate, "bitDepth": 16 if bits <= 16 else 24}
    return {"codec": fmt, "sampleRate": min(rate, 44100 if fmt == "mp3" else 96000), "bitDepth": None}



def export_audio(text, output_dir, stem, *, formats=FORMATS, bits=DEFAULT_BITS, rate=DEFAULT_RATE):
    """Synthesize Polish narration locally and verify each output before saving."""
    if not isinstance(text, str) or not text.strip() or len(text) > 20000 or "\x00" in text:
        raise ValueError("Expected 1–20000 characters of plain text")
    if (not isinstance(stem, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", stem)):
        raise ValueError("Invalid output stem")
    if (not isinstance(formats, (list, tuple)) or not formats
            or any(not isinstance(f, str) or f not in FORMATS for f in formats)
            or len(set(formats)) != len(formats)):
        raise ValueError("Expected unique supported formats")
    profiles = {fmt: audio_profile(fmt, bits=bits, rate=rate) for fmt in formats}
    root = Path(output_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    names = [stem + "." + f for f in formats] + [stem + ".json"]
    if any((root / n).exists() or (root / n).is_symlink() for n in names):
        raise FileExistsError("Output already exists")
    tools = {name: shutil.which(name) for name in ("espeak", "ffmpeg", "ffprobe")}
    if not all(tools.values()):
        raise RuntimeError("Missing optional eSpeak/FFmpeg/FFprobe tools")

    def run(args, **kw):
        return subprocess.run(args, check=True, timeout=120, capture_output=True, **kw)

    with tempfile.TemporaryDirectory(prefix=".autopilot-audio-", dir=root) as tmp:
        stage = Path(tmp)
        source = stage / "source.txt"
        source.write_text(text, encoding="utf-8")
        wav = stage / "source.wav"
        run([tools["espeak"], "-v", "pl", "-s", "150", "-w", str(wav), "-f", str(source)])
        files = []
        source_probe = json.loads(run([tools["ffprobe"], "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate,bits_per_sample", "-of", "json", str(wav)]).stdout)["streams"][0]
        for fmt in formats:
            path = stage / (stem + "." + fmt)
            profile = profiles[fmt]
            actual_rate, depth = profile["sampleRate"], profile["bitDepth"]
            encoder = {"mp3": "libmp3lame", "aac": "aac", "flac": "flac"}.get(fmt, profile["codec"])
            options = []
            if fmt == "flac":
                options = ["-sample_fmt", "s16" if depth == 16 else "s32",
                           "-bits_per_raw_sample", str(depth)]
            # VHQ precision is a libsoxr setting, not the output PCM bit depth.
            # Encode each format directly from the original lossless source.
            run([tools["ffmpeg"], "-hide_banner", "-loglevel", "error", "-nostdin",
                 "-i", str(wav), "-map", "0:a:0", "-af",
                 f"aresample={actual_rate}:resampler=soxr:precision=28",
                 "-c:a", encoder, *options, str(path)])
            probe = json.loads(run([tools["ffprobe"], "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,sample_rate,channels,bits_per_sample,bits_per_raw_sample:format=duration",
                "-of", "json", str(path)]).stdout)
            stream = probe["streams"][0]
            actual_bits = None if depth is None else int(stream.get("bits_per_raw_sample") or stream.get("bits_per_sample") or 0)
            duration = float(probe["format"]["duration"])
            if (stream["codec_name"] != profile["codec"] or int(stream["sample_rate"]) != actual_rate
                    or actual_bits != depth or not math.isfinite(duration) or duration <= 0):
                raise ValueError("Invalid audio output")
            data = path.read_bytes()
            if not data:
                raise ValueError("Empty audio output")
            files.append({"file": path.name, "format": fmt, "codec": stream["codec_name"],
                "durationSeconds": duration, "sampleRate": int(stream["sample_rate"]),
                "channels": int(stream["channels"]), "bitDepth": actual_bits, "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest()})
        result = {"provider": "espeak", "language": "pl", "resampler": "soxr-vhq",
                  "precision": 28, "requested": {"bitDepth": bits, "sampleRate": rate},
                  "source": {"sampleRate": int(source_probe["sample_rate"]),
                             "bitDepth": int(source_probe["bits_per_sample"])},
                  "files": files}
        (stage / (stem + ".json")).write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
        # Exclusive creation prevents clobbering; a failed batch removes only
        # files this invocation successfully created, not existing outputs.
        created = []
        try:
            for name in names:
                dest = root / name
                with dest.open("xb") as out:
                    created.append(dest)
                    out.write((stage / name).read_bytes())
        except Exception:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--stem", default="narration")
    parser.add_argument("--formats", nargs="+", choices=FORMATS, default=list(FORMATS))
    parser.add_argument("--bits", type=int, choices=sorted(PCM), default=DEFAULT_BITS)
    parser.add_argument("--rate", type=int, choices=RATES, default=DEFAULT_RATE)
    args = parser.parse_args()
    print(json.dumps(export_audio(args.input.read_text(encoding="utf-8"),
        args.output_dir, args.stem, formats=args.formats, bits=args.bits, rate=args.rate), indent=2))
