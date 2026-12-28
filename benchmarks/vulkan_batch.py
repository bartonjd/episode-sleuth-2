"""Run staged neutral windows through a selected local whisper.cpp Vulkan device."""

import argparse
import json
import subprocess
import time
from pathlib import Path


def run(a):
    model = a.model.resolve(strict=True)
    exe = a.exe.resolve(strict=True)
    clips = sorted(a.windows.resolve().glob("*.wav"))
    if not clips or a.output.resolve().is_relative_to(a.windows.resolve()):
        raise ValueError("Use existing neutral windows and a fresh sibling output directory")
    durations = {
        r["file_id"]: r["duration_s"]
        for r in json.loads(a.manifest.read_text())["files"]
        if r["kind"] == "video"
    }
    expected = {f"{fid}-{i}" for fid in durations for i in range(5)}
    if expected != {p.stem for p in clips}:
        raise ValueError("Window set differs from the expected five per video")
    output = a.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    device_args = ["-ng"] if a.device == "cpu" else ["-dev", a.device]
    cmd = [
        str(exe),
        "-m",
        str(model),
        "-l",
        "en",
        *device_args,
        "-bs",
        "1",
        "-bo",
        "1",
        "-otxt",
        "-nt",
    ]
    for clip in clips:
        cmd.extend(["-f", str(clip), "-of", str(output / clip.stem)])
    start = time.perf_counter()
    peak = None
    with (
        (output / "provider.log").open("wb") as log,
        subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT) as proc,
    ):
        try:
            if a.measure_rss:
                import psutil

                root = psutil.Process(proc.pid)
                peak = 0
                while proc.poll() is None and time.perf_counter() - start < 900:
                    try:
                        total = sum(
                            p.memory_info().rss for p in [root, *root.children(recursive=True)]
                        )
                        peak = max(peak, total)
                    except psutil.NoSuchProcess:
                        pass
                    time.sleep(0.1)
            proc.wait(timeout=max(1, 900 - (time.perf_counter() - start)))
        finally:
            if proc.poll() is None:
                proc.kill()
    elapsed = time.perf_counter() - start
    log = (output / "provider.log").read_text(errors="replace")
    confirmed = (
        "use gpu    = 0" in log if a.device == "cpu" else f"using Vulkan{a.device} backend" in log
    )
    if proc.returncode or not confirmed:
        raise RuntimeError(f"Backend check failed, exit {proc.returncode}; see private log")
    files = {}
    for fid, duration in durations.items():
        regions = []
        for i, fraction in enumerate((0.1, 0.3, 0.5, 0.7, 0.9)):
            words = (output / f"{fid}-{i}.txt").read_text(encoding="utf-8-sig")
            regions.append([round(duration * fraction, 2), words])
        files[fid] = {"regions": regions, "seconds": 0}
    (output / "acquisition.json").write_text(
        json.dumps(
            dict(
                method=f"whisper.cpp-{a.device}",
                files=files,
                cold_batch_s=elapsed,
                peak_provider_tree_rss=peak,
                per_file_timing="unavailable; use batch wall time",
            )
        )
    )
    print(f"Device {a.device}: {len(clips)} windows in {elapsed:.3f} s; peak RSS {peak}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("exe", "model", "windows", "manifest", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--device", required=True, choices=["cpu", "0", "1"])
    p.add_argument(
        "--measure-rss", action="store_true", help="Sample provider tree using local psutil"
    )
    run(p.parse_args())
