"""Probe an existing faster-whisper-XXL executable and local CT2 model offline."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path


def main(a):
    work = a.output.resolve()
    if work.is_relative_to(a.queries.resolve()) or work.is_relative_to(a.model.resolve()):
        raise ValueError("Use a new scratch directory outside the inputs")
    model = a.model.resolve(strict=True)
    if not (model / "model.bin").is_file():
        raise ValueError("Local CT2 model required")
    work.mkdir(parents=True, exist_ok=False)
    clips, rows = [], {}
    prep = time.perf_counter()
    for video in sorted(a.queries.resolve().glob("*.mp4")):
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
                timeout=60,
            )
        )
        rows[video.stem] = []
        for i, f in enumerate((0.1, 0.3, 0.5, 0.7, 0.9)):
            start = round(duration * f, 2)
            wav = work / f"{video.stem}-{i}.wav"
            subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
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
                    str(wav),
                ],
                check=True,
                timeout=120,
            )
            clips.append(wav)
            rows[video.stem].append((start, wav))
    prep_s = time.perf_counter() - prep
    cmd = [
        str(a.exe.resolve(strict=True)),
        *map(str, clips),
        "--model_dir",
        str(model.parent),
        "--model",
        model.name.removeprefix("faster-whisper-"),
        "--language",
        "en",
        "--device",
        "cuda",
        "--compute_type",
        "float16",
        "--beam_size",
        "1",
        "--vad_filter",
        "False",
        "--output_format",
        "txt",
        "--output_dir",
        str(work),
        "--beep_off",
    ]
    env = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    start = time.perf_counter()
    with (work / "provider.log").open("wb") as log:
        proc = subprocess.run(
            cmd, cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=900, check=False
        )
    elapsed = time.perf_counter() - start
    (work / "provider-status.json").write_text(
        json.dumps(dict(exit_code=proc.returncode, elapsed_s=elapsed))
    )
    if proc.returncode:
        raise RuntimeError(
            f"GPU provider exited with {proc.returncode}; outputs are diagnostic only"
        )
    files = {}
    for ident, parts in rows.items():
        files[ident] = dict(
            seconds=0,
            regions=[
                [t, wav.with_suffix(".txt").read_text(encoding="utf-8-sig")] for t, wav in parts
            ],
        )
    (work / "acquisition.json").write_text(
        json.dumps(
            dict(
                method="ct2-cuda",
                files=files,
                prep_s=prep_s,
                cold_batch_s=elapsed,
                per_file_timing="unavailable; use batch wall time",
            )
        )
    )
    print(len(clips), "windows", prep_s, "s prepare", elapsed, "s provider")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("exe", "model", "queries", "output"):
        p.add_argument(arg, type=Path)
    main(p.parse_args())
