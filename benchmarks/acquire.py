"""Time local acquisition on neutral video copies. Outputs contain private dialogue."""

import argparse
import json
import subprocess
import time
from pathlib import Path


def ffmpeg(options):
    return subprocess.check_output(
        ["ffmpeg", "-nostdin", "-v", "error", *options], stderr=subprocess.DEVNULL, timeout=120
    )


def acquire(args):
    videos = sorted(args.queries.glob("*.mp4"))
    if (
        not videos
        or args.output.exists()
        or args.output.resolve().is_relative_to(args.queries.resolve())
    ):
        raise ValueError("Expected neutral MP4 copies and a fresh output outside the input")
    init = time.perf_counter()
    if args.method == "vosk":
        import vosk

        vosk.SetLogLevel(-1)
        model = vosk.Model(str(args.model.resolve(strict=True)))
    elif args.method == "whisper":
        import torch
        import whisper

        torch.set_num_threads(4)
        model = whisper.load_model(str(args.model.resolve(strict=True)), device=args.device)
    init_s = time.perf_counter() - init
    files = {}
    for video in videos:
        started = time.perf_counter()
        try:
            duration = float(
                subprocess.check_output(
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "format=duration",
                        "-of",
                        "default=nw=1:nk=1",
                        str(video),
                    ],
                    timeout=45,
                )
            )
            if args.method == "embedded":
                raw = ffmpeg(
                    ["-i", str(video), "-map", "0:s:0", "-c:s", "srt", "-f", "srt", "pipe:1"]
                )
                value = {"srt": raw.decode("utf-8-sig")}
            else:
                regions = []
                for fraction in (0.1, 0.3, 0.5, 0.7, 0.9):
                    start = round(min(duration - 12, max(0, duration * fraction)), 2)
                    pcm = ffmpeg(
                        [
                            "-ss",
                            str(start),
                            "-i",
                            str(video),
                            "-t",
                            "12",
                            "-map",
                            "0:a:0",
                            "-ac",
                            "1",
                            "-ar",
                            "16000",
                            "-f",
                            "s16le",
                            "pipe:1",
                        ]
                    )
                    if args.method == "vosk":
                        decoder = vosk.KaldiRecognizer(model, 16000)
                        parts = []
                        for i in range(0, len(pcm), 8000):
                            if decoder.AcceptWaveform(pcm[i : i + 8000]):
                                parts.append(json.loads(decoder.Result())["text"])
                        parts.append(json.loads(decoder.FinalResult())["text"])
                        text = " ".join(parts)
                    else:
                        import numpy as np

                        samples = np.frombuffer(pcm, dtype="<i2").astype("float32") / 32768
                        text = model.transcribe(
                            samples,
                            language="en",
                            temperature=0,
                            fp16=args.device == "cuda",
                            condition_on_previous_text=False,
                        )["text"]
                    regions.append([start, text])
                value = {"regions": regions}
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
            value = {"error": type(exc).__name__}
        files[video.stem] = dict(**value, seconds=time.perf_counter() - started)
    args.output.write_text(json.dumps(dict(method=args.method, init_s=init_s, files=files)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=["embedded", "vosk", "whisper"])
    parser.add_argument("queries", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    args = parser.parse_args()
    if args.method != "embedded" and not args.model:
        parser.error("A local model is required")
    acquire(args)
