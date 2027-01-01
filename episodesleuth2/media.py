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
from .subtitles import LANG, TEXT_SUFFIXES, language, parse_cues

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
                "format=duration:stream=index,codec_name,codec_type:stream_tags=language,title:stream_disposition=forced,comment",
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


BITMAP_FILES = (".sup", ".idx", ".mks")


def _neighbors(path):
    prefix = path.stem.casefold() + "."
    for item in sorted(path.parent.iterdir()):
        if item == path or not item.name.casefold().startswith(prefix):
            continue
        if (
            item.suffix.lower() not in (*TEXT_SUFFIXES, *BITMAP_FILES)
            or item.is_symlink()
            or not item.is_file()
        ):
            continue
        tags = item.stem.casefold().split(".")[prefix.count(".") :]
        if any(tag not in LANG and tag not in {"sdh", "cc", "default"} for tag in tags):
            continue
        codes = [language(tag) for tag in tags if tag in LANG]
        if len(codes) <= 1:
            yield item, codes[0] if codes else "und"


def _allowed(lang, settings):
    return lang == "und" or settings.language in ("auto", "generic", lang)


def _paired(path):
    if path.suffix.lower() == ".sub":
        path = path.with_suffix(".idx")
    if path.suffix.lower() == ".idx":
        if not all(p.is_file() and not p.is_symlink() for p in (path, path.with_suffix(".sub"))):
            raise ValueError("VobSub requires a matching .idx and .sub pair")
    return path


def recognize(jobs, settings, stop, issues, *, query=None):
    for source, index, lang in jobs:
        checkpoint(stop)
        try:
            track = _bitmap(source, index, lang, settings, stop)
            if (
                query
                and query.suffix.lower() not in (*BITMAP_FILES, ".sub")
                and query.resolve() != source
            ):
                track = Track("Sidecar bitmap OCR", track.language, track.cues, track.backend)
            if track.cues:
                yield track
            else:
                issues.append("Bitmap OCR returned no dialogue")
        except (ValueError, OSError, RuntimeError) as exc:
            issues.append(str(exc))


def extract(path: Path, settings: Settings, stop: Event, *, pending=None, neighbors=True):
    """Collect text first. The engine can defer OCR until after text verification."""
    checkpoint(stop)
    path = _paired(path.resolve(strict=True))
    if path.suffix.lower() in TEXT_SUFFIXES:
        return None, [Track("Subtitle", settings.language, parse_cues(path.read_bytes()))], []
    info = probe(path, stop)
    jobs = []
    duration = float(info.get("format", {}).get("duration") or 0)
    tracks = []
    issues = []
    for stream in info.get("streams", []):
        codec = stream.get("codec_name")
        checkpoint(stop)
        disposition = stream.get("disposition", {})
        title = stream.get("tags", {}).get("title", "").casefold()
        if (
            stream.get("codec_type") != "subtitle"
            or disposition.get("forced")
            or disposition.get("comment")
            or "commentary" in title
            or "forced" in title
        ):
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
            elif codec in BITMAP:
                jobs.append((path, index, lang))
        except (ValueError, OSError, RuntimeError) as exc:
            issues.append(str(exc))
    if neighbors and path.suffix.lower() not in BITMAP_FILES:
        try:
            for sidecar, lang in _neighbors(path):
                checkpoint(stop)
                if not _allowed(lang, settings):
                    continue
                try:
                    if sidecar.suffix.lower() in TEXT_SUFFIXES:
                        cues = parse_cues(sidecar.read_bytes())
                        tracks.append(
                            Track("Sidecar", lang if lang != "und" else settings.language, cues)
                        )
                    else:
                        extra = probe(_paired(sidecar), stop)
                        for stream in extra.get("streams", []):
                            flags = stream.get("disposition", {})
                            if (
                                stream.get("codec_name") not in BITMAP
                                or flags.get("forced")
                                or flags.get("comment")
                            ):
                                continue
                            code = language(stream.get("tags", {}).get("language", "und"))
                            if code == "und":
                                code = lang if lang != "und" else settings.language
                            if _allowed(code, settings):
                                jobs.append((sidecar, stream["index"], code))
                except (ValueError, OSError, RuntimeError) as exc:
                    issues.append(f"Sidecar {sidecar.name}: {exc}")
        except OSError as exc:
            issues.append(f"Could not scan neighboring captions: {exc}")
    if pending is not None:
        pending.extend(jobs)
    elif not tracks:
        tracks.extend(recognize(jobs, settings, stop, issues))
    return duration, tracks, issues


def speech(
    path: Path, duration: float, settings: Settings, stop: Event, *, retry=False, windows=None
) -> Track:
    if not Path(settings.whisper_exe).is_file() or not Path(settings.whisper_model).is_file():
        raise ValueError("Choose an existing whisper.cpp executable and model for audio")
    if duration < 25:
        raise ValueError("Insufficient audio duration")
    lang = settings.language if settings.language not in ("auto", "generic") else "auto"
    with tempfile.TemporaryDirectory(prefix="es2-speech-") as folder:
        root = Path(folder)
        fractions = (0.17, 0.37, 0.57, 0.77, 0.97) if retry else (0.1, 0.3, 0.5, 0.7, 0.9)
        positions = windows or [f * duration for f in fractions]
        times = sorted({round(min(t, duration - 12), 2) for t in positions})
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
        return Track("Speech retry" if retry else "Speech", lang, tuple(cues), backend)
