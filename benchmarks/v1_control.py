"""Run the pinned upstream CLI against private, neutrally named media copies."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PIN = "82571c523c5420e1c39de4101acbcbfa6346f06f"


def run(args):
    source, target, season, references, model, manifest = [
        p.resolve()
        for p in (
            args.checkout,
            args.output,
            args.season,
            args.references,
            args.model,
            args.manifest,
        )
    ]
    if any(target.is_relative_to(p) for p in (season, references, model, source)):
        raise ValueError("Use a fresh output directory outside all input trees")
    if (
        subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
        != PIN
    ):
        raise ValueError("Unexpected baseline revision")
    if not (model / "am/final.mdl").is_file():
        raise ValueError("An existing local Vosk model is required")
    rows = json.loads(manifest.read_text())["files"]
    target.mkdir(parents=True, exist_ok=False)
    queries = target / "queries"
    queries.mkdir()
    for row in rows:
        if row["kind"] == "video":
            media = (season / row["relative_path"]).resolve(strict=True)
            if not media.is_relative_to(season) or not re.fullmatch(
                r"[0-9a-f]{64}", row["file_id"]
            ):
                raise ValueError("Invalid manifest entry")
            staged = queries / (row["file_id"] + media.suffix)
            with media.open("rb") as inp, staged.open("xb") as out:
                shutil.copyfileobj(inp, out)
            with staged.open("rb") as inp:
                if hashlib.file_digest(inp, "sha256").hexdigest() != row["sha256"]:
                    raise ValueError("Staged media differs from the manifest")
    cfg = target / "config.json"
    db = target / "control.db"
    cfg.write_text(
        json.dumps(
            {
                "database": {"path": str(db)},
                "stt": {"engine": "vosk", "model_size": "small", "vosk_model_path": str(model)},
            }
        )
    )
    env = dict(
        os.environ,
        PYTHONPATH=str(source),
        PYTHONDONTWRITEBYTECODE="1",
        EPISODESLEUTH_CONFIG_DIR=str(target),
        XDG_CONFIG_HOME=str(target),
        APPDATA=str(target),
        LOCALAPPDATA=str(target),
        USERPROFILE=str(target),
    )
    timings = {}
    for name, module, options in [
        ("index-season", "build_fingerprints", ["--dir", str(season), "--language", "en"]),
        ("index-library", "build_fingerprints", ["--dir", str(references), "--language", "en"]),
        ("identify", "identify", ["--dir", str(queries), "--json", str(target / "results.json")]),
    ]:
        start = time.perf_counter()
        with (target / (name + ".log")).open("wb") as log:
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "cli." + module,
                    "--db",
                    str(db),
                    "--config",
                    str(cfg),
                    "--workers",
                    "1",
                    *options,
                ],
                env=env,
                cwd=target,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
        timings[name] = time.perf_counter() - start
        (target / "timing.json").write_text(json.dumps(timings, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("checkout", "output", "season", "references", "model", "manifest"):
        parser.add_argument("--" + key, type=Path, required=True)
    run(parser.parse_args())
