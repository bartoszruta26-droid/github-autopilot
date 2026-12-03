"""Optional local Piper TTS and downloaded narration conversion.

Not a ChatGPT Read Aloud API. No network, model downloads, publication or
automatic installation. Use a user-authorized output directory.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import stat
import tempfile
import time
from autopilot.audio_bwe_pipeline import expand_for_export, validate_spec
from autopilot.audio_bwe_hifigan import HIFI_RATES
from autopilot.audio_bwe import read_pcm16, MAX_SECONDS

FORMATS = ("wav", "mp3", "aac", "flac")
# Supported formats and default outputs are deliberately separate.
DEFAULT_FORMATS = ("mp3",)
MP3_BIT_RATE = 320_000
MP3_SAMPLE_RATE = 44100
PCM = {8: "pcm_u8", 16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_s32le", 64: "pcm_f64le"}
RATES = (22050, 44100, 96000, 192000, 320000)
DEFAULT_BITS = 24
DEFAULT_RATE = 96000
MAX_IMPORT_BYTES = 256 * 1024 * 1024
IMPORT_FORMATS = {'.wav':'wav', '.mp3':'mp3', '.aac':'aac', '.flac':'flac',
                  '.m4a':'mov', '.mp4':'mov', '.ogg':'ogg', '.opus':'ogg', '.webm':'matroska'}


def audio_profile(fmt, *, bits=DEFAULT_BITS, rate=DEFAULT_RATE):
    """Report actual target format; compressed formats do not have PCM bit depth."""
    if fmt not in FORMATS or type(bits) is not int or bits not in PCM or type(rate) is not int or rate not in RATES:
        raise ValueError("Unsupported audio profile")
    if fmt == "wav":
        return {"codec": PCM[bits], "sampleRate": rate, "bitDepth": bits}
    if fmt == "flac":
        return {"codec": "flac", "sampleRate": rate, "bitDepth": 16 if bits <= 16 else 24}
    if fmt == "mp3":
        # MPEG-2 at 22.05 kHz cannot encode 320 kb/s. Use MPEG-1 at 44.1 kHz.
        return {"codec": "mp3", "sampleRate": MP3_SAMPLE_RATE, "bitDepth": None,
                "bitRate": MP3_BIT_RATE}
    return {"codec": fmt, "sampleRate": min(rate, 96000), "bitDepth": None}



class AudioBudgetExpired(TimeoutError):
    """The shared audio operation budget has expired."""


def _deadline(seconds):
    if type(seconds) is not int or not 1 <= seconds <= 900:
        raise ValueError("Expected audio budget of 1–900 seconds")
    return time.monotonic() + seconds


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise AudioBudgetExpired("Audio operation budget expired")
    return min(120, remaining)


def _run(args, *, deadline, **kw):
    try:
        result = subprocess.run(args, check=True, timeout=_remaining(deadline),
                                capture_output=True, **kw)
    except subprocess.TimeoutExpired:
        raise AudioBudgetExpired("Audio subprocess timed out") from None
    _remaining(deadline)
    return result


def _local_file(path):
    if path is None:
        raise ValueError("A local file is required")
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise FileNotFoundError("Expected a regular local file")
    return p.resolve()


def _synthesize_piper(text, model, config, wav, *, deadline):
    command = shutil.which("piper")
    if not command:
        raise RuntimeError("Piper is unavailable; install it explicitly. No eSpeak fallback.")
    _run([command, "-m", str(model), "-c", str(config), "-f", str(wav)],
         input=text.encode("utf-8"), deadline=deadline)


def export_audio(text, output_dir, stem, *, formats=DEFAULT_FORMATS, bits=DEFAULT_BITS,
                 rate=DEFAULT_RATE, engine="piper", model=None, config=None,
                 budget_seconds=300, bwe=None):
    """Synthesize locally using a user-selected model; eSpeak is explicit only."""
    deadline = _deadline(budget_seconds)
    if not isinstance(text, str) or not text.strip() or len(text) > 20000 or "\x00" in text:
        raise ValueError("Expected 1–20000 characters of plain text")
    if engine not in ("piper", "espeak"):
        raise ValueError("Unsupported synthesis engine")
    if engine == "piper":
        model = _local_file(model)
        if model.suffix != ".onnx":
            raise ValueError("Expected local ONNX voice")
        config = _local_file(config if config is not None else str(model)+".json")
        json.loads(config.read_text(encoding="utf-8"))
    elif model is not None or config is not None:
        raise ValueError("Model/config are only for Piper")

    def provide(stage):
        wav = stage / "source.wav"
        if engine == "piper":
            _synthesize_piper(text, model, config, wav, deadline=deadline)
        else:
            command = shutil.which("espeak")
            if not command:
                raise RuntimeError("eSpeak unavailable")
            source = stage / "source.txt"
            source.write_text(text, encoding="utf-8")
            _run([command, "-v", "pl", "-s", "150", "-w", str(wav), "-f", str(source)], deadline=deadline)
        return wav

    return _export(provide, output_dir, stem, formats=formats, bits=bits, rate=rate,
                   provider=engine, language="pl", deadline=deadline, bwe=bwe)


def import_audio(source, output_dir, stem, *, formats=DEFAULT_FORMATS, bits=DEFAULT_BITS,
                 rate=DEFAULT_RATE, budget_seconds=300, bwe=None):
    """Convert an existing completed audio download; never fetch or claim its origin."""
    return _import_audio(source, output_dir, stem, formats=formats, bits=bits,
                         rate=rate, deadline=_deadline(budget_seconds), bwe=bwe)


def _copy_import_source(source, dest, *, deadline):
    """Bound the private snapshot; do not follow a swapped leaf symlink.

    Parent directories must belong to the authorized executor. This is not
    protection against an untrusted process with the same filesystem access.
    """
    _remaining(deadline)
    source, dest = Path(source), Path(dest)
    if source.is_symlink():
        raise ValueError("Symbolic link not allowed")
    fd = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                 | getattr(os, "O_NONBLOCK", 0))
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 1 <= before.st_size <= MAX_IMPORT_BYTES:
            raise ValueError("Expected bounded nonempty regular audio file")
        stream = os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise
    with stream:
        def identity(info):
            return (info.st_dev, info.st_ino, info.st_size,
                    info.st_mtime_ns, info.st_ctime_ns)
        if identity(source.lstat()) != identity(before):
            raise ValueError("Source identity changed before import")
        total = 0
        with dest.open("xb") as out:
            while True:
                _remaining(deadline)
                chunk = stream.read(min(1024 * 1024, before.st_size - total + 1))
                _remaining(deadline)
                if not chunk:
                    break
                total += len(chunk)
                if total > before.st_size:
                    raise ValueError("Source grew during import")
                out.write(chunk)
            if (total != before.st_size or identity(os.fstat(stream.fileno())) != identity(before)
                    or identity(source.lstat()) != identity(before)):
                raise ValueError("Source changed during import")
        _remaining(deadline)


def _import_audio(source, output_dir, stem, *, formats, bits, rate, deadline, bwe=None):
    _remaining(deadline)
    if source is None:
        raise ValueError("A local file is required")
    source = Path(source)
    if source.suffix.lower() not in IMPORT_FORMATS:
        raise ValueError("Unsupported imported media type")

    def provide(stage):
        copy = stage / ("source" + source.suffix.lower())
        _copy_import_source(source, copy, deadline=deadline)
        return copy

    return _export(provide, output_dir, stem, formats=formats, bits=bits, rate=rate,
                   provider="imported_audio", language=None, deadline=deadline, bwe=bwe)


def _publish_outputs(stage, root, names, *, deadline=None):
    """Expose complete files without overwriting; publish the manifest last.

    The staging directory and output directory share a filesystem. A crash
    can leave complete audio files without a manifest: reconcile rather than
    overwrite. Use a dedicated output directory with no concurrent writers.
    """
    created = []
    try:
        for name in names:
            if deadline is not None:
                _remaining(deadline)
            source, dest = stage / name, root / name
            info = source.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("Expected private regular staged output")
            if os.name == "posix":
                source.chmod(0o600)
            os.link(source, dest)
            created.append((dest, info.st_dev, info.st_ino))
            if deadline is not None:
                _remaining(deadline)
    except Exception:
        for dest, device, inode in reversed(created):
            try:
                info = dest.lstat()
                if (info.st_dev, info.st_ino) == (device, inode):
                    dest.unlink()
            except FileNotFoundError:
                pass
        raise


def _export(provide, output_dir, stem, *, formats, bits, rate, provider, language, deadline, bwe=None):
    _remaining(deadline)
    if bwe is not None:
        validate_spec(bwe)
    if (not isinstance(stem, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", stem)):
        raise ValueError("Invalid output stem")
    if (not isinstance(formats, (list, tuple)) or not formats
            or any(not isinstance(f, str) or f not in FORMATS for f in formats)
            or len(set(formats)) != len(formats)):
        raise ValueError("Expected unique supported formats")
    profiles = {fmt: audio_profile(fmt, bits=bits, rate=rate) for fmt in formats}
    root = Path(output_dir).resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    names = [stem + "." + f for f in formats] + [stem + ".json"]
    if any((root / n).exists() or (root / n).is_symlink() for n in names):
        raise FileExistsError("Output already exists")
    tools = {name: shutil.which(name) for name in ("ffmpeg", "ffprobe")}
    if not all(tools.values()):
        raise RuntimeError("Missing FFmpeg/FFprobe tools")

    def run(args, **kw):
        return _run(args, deadline=deadline, **kw)

    with tempfile.TemporaryDirectory(prefix=".autopilot-audio-", dir=root) as tmp:
        stage = Path(tmp)
        _remaining(deadline)
        wav = provide(stage)
        _remaining(deadline)
        if not wav.is_file() or wav.stat().st_size == 0:
            raise ValueError("Missing or empty audio source")
        input_args = ["-protocol_whitelist", "file,pipe", "-f",
                      IMPORT_FORMATS[wav.suffix.lower()]]
        files = []
        source_probe = json.loads(run([tools["ffprobe"], "-v", "error", *input_args,
            "-select_streams", "a:0", "-show_entries",
            "stream=codec_name,sample_rate,channels,bits_per_sample,bits_per_raw_sample",
            "-of", "json", str(wav)]).stdout)["streams"][0]
        source_bits = int(source_probe.get("bits_per_raw_sample") or source_probe.get("bits_per_sample") or 0) or None
        with wav.open("rb") as stream:
            source_hash = hashlib.file_digest(stream, "sha256").hexdigest()
        encoded_source, encoded_args = wav, input_args
        bwe_receipt = None
        if bwe is not None:
            bwe_stage = stage / "bwe"
            bwe_stage.mkdir(mode=0o700)
            model_input = wav
            prepared = None
            if bwe.get("engine") == "hifiganbwe":
                native_rate = int(source_probe["sample_rate"])
                if native_rate not in HIFI_RATES or int(source_probe["channels"]) != 1:
                    raise ValueError("HiFi-GAN requires supported native mono source")
                if wav.suffix.lower() != ".wav" or source_probe["codec_name"] != "pcm_s16le":
                    model_input = bwe_stage / "native-pcm.wav"
                    # Decode at the original rate and channel count, not a resample.
                    # One extra second makes overlong input fail validation, not truncate silently.
                    run([tools["ffmpeg"], "-hide_banner", "-loglevel", "error", "-nostdin",
                         *input_args, "-i", str(wav), "-map", "0:a:0", "-map_metadata", "-1",
                         "-map_chapters", "-1", "-t", str(MAX_SECONDS+1),
                         "-c:a", "pcm_s16le", str(model_input)])
                    decoded, _ = read_pcm16(model_input, rate=native_rate)
                    prepared = {"method": "decode-native-mono-pcm16-v1",
                                "originalSha256": source_hash,
                                "decodedSha256": decoded["sha256"],
                                "sampleRate": native_rate}
            encoded_source, bwe_receipt = expand_for_export(model_input, bwe_stage, spec=bwe, run=run)
            expected_input = source_hash if prepared is None else prepared["decodedSha256"]
            if bwe_receipt["input"]["sha256"] != expected_input:
                raise ValueError("BWE source identity mismatch")
            if prepared is not None:
                bwe_receipt["sourcePreparation"] = prepared
            encoded_args = ["-protocol_whitelist", "file,pipe", "-f", "wav"]
            _remaining(deadline)
        for fmt in formats:
            _remaining(deadline)
            path = stage / (stem + "." + fmt)
            profile = profiles[fmt]
            actual_rate, depth = profile["sampleRate"], profile["bitDepth"]
            encoder = {"mp3": "libmp3lame", "aac": "aac", "flac": "flac"}.get(fmt, profile["codec"])
            options = []
            if fmt == "mp3":
                options = ["-b:a", str(MP3_BIT_RATE), "-abr", "0", "-compression_level", "0"]
            elif fmt == "flac":
                options = ["-sample_fmt", "s16" if depth == 16 else "s32",
                           "-bits_per_raw_sample", str(depth)]
            # VHQ precision is a libsoxr setting, not the output PCM bit depth.
            # Resample before encoding each format directly from the original source.
            run([tools["ffmpeg"], "-hide_banner", "-loglevel", "error", "-nostdin",
                 *encoded_args, "-i", str(encoded_source), "-map", "0:a:0",
                 "-map_metadata", "-1", "-map_chapters", "-1", "-af",
                 f"aresample={actual_rate}:resampler=soxr:precision=28",
                 "-c:a", encoder, *options, str(path)])
            probe = json.loads(run([tools["ffprobe"], "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name,sample_rate,channels,bits_per_sample,bits_per_raw_sample,bit_rate:format=duration",
                "-of", "json", str(path)]).stdout)
            stream = probe["streams"][0]
            actual_bits = None if depth is None else int(stream.get("bits_per_raw_sample") or stream.get("bits_per_sample") or 0)
            duration = float(probe["format"]["duration"])
            if (stream["codec_name"] != profile["codec"] or int(stream["sample_rate"]) != actual_rate
                    or actual_bits != depth or not math.isfinite(duration) or duration <= 0):
                raise ValueError("Invalid audio output")
            if fmt == "mp3" and str(stream.get("bit_rate")) != str(MP3_BIT_RATE):
                raise ValueError("MP3 stream does not meet 320 kb/s profile")
            size = path.stat().st_size
            if not size:
                raise ValueError("Empty audio output")
            with path.open("rb") as stream_file:
                digest = hashlib.file_digest(stream_file, "sha256").hexdigest()
            files.append({"file": path.name, "format": fmt, "codec": stream["codec_name"],
                "durationSeconds": duration, "sampleRate": int(stream["sample_rate"]),
                "channels": int(stream["channels"]), "bitDepth": actual_bits, "bytes": size,
                "sha256": digest})
            if fmt == "mp3":
                files[-1]["bitRate"] = int(stream["bit_rate"])
        result = {"provider": provider, "language": language, "resampler": "soxr-vhq",
                  "precision": 28, "requested": {"bitDepth": bits, "sampleRate": rate},
                  "source": {"sampleRate": int(source_probe["sample_rate"]),
                             "bitDepth": source_bits, "codec": source_probe["codec_name"],
                             "sha256": source_hash},
                  "files": files}
        if bwe_receipt is not None:
            result["bwe"] = bwe_receipt
        (stage / (stem + ".json")).write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
        _publish_outputs(stage, root, names, deadline=deadline)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--input", type=Path)
    inputs.add_argument("--import-audio", type=Path)
    parser.add_argument("--engine", choices=("piper","espeak"), default="piper")
    parser.add_argument("--model", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--stem", default="narration")
    parser.add_argument("--formats", nargs="+", choices=FORMATS, default=list(DEFAULT_FORMATS))
    parser.add_argument("--bits", type=int, choices=sorted(PCM), default=DEFAULT_BITS)
    parser.add_argument("--rate", type=int, choices=RATES, default=DEFAULT_RATE)
    parser.add_argument("--budget-seconds", type=int, default=300)
    parser.add_argument("--bwe-model", type=Path)
    parser.add_argument("--bwe-model-sha256")
    parser.add_argument("--bwe-device", choices=("cpu", "cuda"))
    parser.add_argument("--bwe-engine", choices=("waveform", "hifiganbwe"))
    parser.add_argument("--bwe-authorized", action="store_true")
    args = parser.parse_args()
    options = dict(formats=args.formats, bits=args.bits, rate=args.rate,
                   budget_seconds=args.budget_seconds)
    if any((args.bwe_model, args.bwe_model_sha256, args.bwe_device, args.bwe_engine, args.bwe_authorized)):
        if not (args.bwe_model and args.bwe_model_sha256 and args.bwe_authorized):
            parser.error("BWE requires local model, SHA-256 and explicit authorization")
        options["bwe"] = {"model": args.bwe_model, "model_sha256": args.bwe_model_sha256,
                          "device": args.bwe_device or "cpu", "authorized": True,
                          "engine": args.bwe_engine or "waveform"}
    if args.import_audio is not None:
        if args.model is not None or args.config is not None:
            parser.error("Import does not use a TTS model")
        result = import_audio(args.import_audio,args.output_dir,args.stem,**options)
    else:
        result = export_audio(args.input.read_text(encoding="utf-8"),
            args.output_dir,args.stem,engine=args.engine,model=args.model,config=args.config,**options)
    print(json.dumps(result, indent=2))
