"""Read local streams with bounded, cancellable helper processes."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from threading import Event

from .model import Cue, Track, checkpoint
from .settings import Settings
from .subtitles import language, parse_cues

TEXT = {"subrip", "srt", "webvtt", "mov_text", "ass", "ssa", "eia_608", "text"}
BITMAP = {"dvd_subtitle", "hdmv_pgs_subtitle"}
INPUT = ["-protocol_whitelist", "file,pipe"]


def helper(argv, stop: Event, timeout=60, *, verify_backend: str = "") -> bytes:
    checkpoint(stop)
    if getattr(sys, "frozen", False) and argv[0] in ("ffprobe", "ffmpeg"):
        argv = [str(Path(sys._MEIPASS) / "media-tools" / (argv[0] + ".exe")), *argv[1:]]
    with subprocess.Popen(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as proc:
        deadline = time.monotonic() + timeout
        try:
            while True:
                checkpoint(stop)
                try:
                    data, err = proc.communicate(timeout=0.2)
                    break
                except subprocess.TimeoutExpired:
                    if time.monotonic() >= deadline:
                        raise TimeoutError(
                            f"{Path(argv[0]).name} exceeded {timeout} seconds"
                        ) from None
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
    if proc.returncode:
        raise RuntimeError(f"{Path(argv[0]).name} failed (exit {proc.returncode})")
    if verify_backend and verify_backend.encode() not in err + data:
        raise RuntimeError("Speech provider could not verify the requested device")
    return data


def probe(path: Path, stop: Event):
    return json.loads(
        helper(
            [
                "ffprobe",
                "-v",
                "error",
                *INPUT,
                "-show_entries",
                "format=duration:stream=index,codec_name,codec_type:stream_tags=language:stream_disposition=forced",
                "-of",
                "json",
                str(path),
            ],
            stop,
        )
    )


def _bitmap(path: Path, index: int, lang: str, settings: Settings, stop: Event) -> Track:
    if not settings.ocr_exe or not Path(settings.ocr_exe).is_file():
        raise ValueError("Select a local Tesseract executable for bitmap captions")
    info = json.loads(
        helper(
            [
                "ffprobe",
                "-v",
                "error",
                *INPUT,
                "-select_streams",
                str(index),
                "-show_entries",
                "packet=pts_time",
                "-of",
                "json",
                str(path),
            ],
            stop,
        )
    )
    times = sorted({float(r["pts_time"]) for r in info.get("packets", []) if "pts_time" in r})
    if len(times) > 48:
        times = [times[round(i * (len(times) - 1) / 47)] for i in range(48)]
    cues = []
    codes = {"en": "eng", "es": "spa", "de": "deu", "fr": "fra"}
    with tempfile.TemporaryDirectory(prefix="es2-ocr-") as folder:
        for t in times:
            checkpoint(stop)
            # Composite subtitle packets onto a blank canvas without decoding the main video.
            image = Path(folder) / "caption.png"
            seek = ["-ss", str(t)] if t > 0 and path.suffix.lower() != ".sup" else []
            at = 0.2 if seek else max(0, t) + 0.2
            helper(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=black:s=1920x1080:r=5:d={at + 1}",
                    *seek,
                    *INPUT,
                    "-i",
                    str(path),
                    "-filter_complex",
                    f"[0:v][1:{index}]overlay",
                    "-ss",
                    str(at),
                    "-frames:v",
                    "1",
                    str(image),
                ],
                stop,
            )
            if not image.exists():
                continue
            options = ["--tessdata-dir", settings.ocr_data] if settings.ocr_data else []
            raw = helper(
                [
                    settings.ocr_exe,
                    str(image),
                    "stdout",
                    *options,
                    "-l",
                    codes.get(lang, "eng"),
                    "--psm",
                    "6",
                ],
                stop,
            )
            text = raw.decode(errors="replace").strip()
            image.unlink()
            if text and (not cues or text != cues[-1].text):
                cues.append(Cue(int(t * 1000), int(t * 1000) + 1200, text))
    return Track("Bitmap OCR", lang, tuple(cues), "Tesseract CPU")


def extract(path: Path, settings: Settings, stop: Event):
    """Return duration, independent tracks and acquisition diagnostics."""
    path = path.resolve(strict=True)
    if path.suffix.lower() in {".srt", ".vtt"}:
        return None, [Track("Subtitle", settings.language, parse_cues(path.read_bytes()))], []
    info = probe(path, stop)
    duration = float(info.get("format", {}).get("duration") or 0)
    tracks = []
    issues = []
    for stream in info.get("streams", []):
        codec = stream.get("codec_name")
        if stream.get("codec_type") != "subtitle" or stream.get("disposition", {}).get("forced"):
            continue
        lang = language(stream.get("tags", {}).get("language", "und"))
        if settings.language not in ("auto", "generic", lang) and lang != "und":
            issues.append("Subtitle language differs from selection")
            continue
        if lang == "und" and settings.language != "auto":
            lang = settings.language
        index = stream["index"]
        try:
            if codec in TEXT:
                data = helper(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        *INPUT,
                        "-i",
                        str(path),
                        "-map",
                        f"0:{index}",
                        "-c:s",
                        "srt",
                        "-f",
                        "srt",
                        "pipe:1",
                    ],
                    stop,
                )
                tracks.append(Track(f"Embedded {codec}", lang, parse_cues(data)))
            elif codec in BITMAP and not tracks:
                tracks.append(_bitmap(path, index, lang, settings, stop))
        except (ValueError, OSError, RuntimeError) as exc:
            issues.append(str(exc))
    if not tracks:
        for suffix in (".srt", ".vtt"):
            sidecar = path.with_suffix(suffix)
            if sidecar.is_file():
                try:
                    tracks.append(
                        Track("Sidecar", settings.language, parse_cues(sidecar.read_bytes()))
                    )
                except (ValueError, OSError) as exc:
                    issues.append(str(exc))
    return duration, tracks, issues


def speech(path: Path, duration: float, settings: Settings, stop: Event) -> Track:
    if not Path(settings.whisper_exe).is_file() or not Path(settings.whisper_model).is_file():
        raise ValueError("Choose an existing whisper.cpp executable and model for audio")
    if duration < 25:
        raise ValueError("Insufficient audio duration")
    lang = settings.language if settings.language not in ("auto", "generic") else "auto"
    with tempfile.TemporaryDirectory(prefix="es2-speech-") as folder:
        root = Path(folder)
        times = sorted(
            {round(min(f * duration, duration - 12), 2) for f in (0.1, 0.3, 0.5, 0.7, 0.9)}
        )
        inputs = []
        for i, t in enumerate(times):
            clip = root / f"{i}.wav"
            helper(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-ss",
                    str(t),
                    *INPUT,
                    "-i",
                    str(path),
                    "-t",
                    "12",
                    "-map",
                    "0:a:0",
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    str(clip),
                ],
                stop,
            )
            inputs.extend(["-f", str(clip), "-of", str(root / str(i))])
        base = [
            settings.whisper_exe,
            "-m",
            settings.whisper_model,
            "-l",
            lang,
            "-bs",
            "1",
            "-bo",
            "1",
            "-nt",
            "-otxt",
        ]
        backend = "CPU"
        if settings.backend != "cpu":
            device = "1" if settings.backend == "vulkan1" else "0"
            try:
                helper(
                    [*base, "-dev", device, *inputs],
                    stop,
                    180,
                    verify_backend=f"using Vulkan{device} backend",
                )
                backend = f"Vulkan {device}"
            except (RuntimeError, OSError):
                for output in root.glob("*.txt"):
                    output.unlink()
                backend = "CPU (GPU fallback)"
        if backend.startswith("CPU"):
            helper([*base, "-ng", *inputs], stop, 180)
        cues = []
        for i, t in enumerate(times):
            text = (root / f"{i}.txt").read_text(encoding="utf-8-sig").strip()
            if text:
                cues.append(Cue(round(t * 1000), round(t * 1000) + 12000, text))
        return Track("Speech", lang, tuple(cues), backend)
