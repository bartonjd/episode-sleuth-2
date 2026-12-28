"""Inventory a read-only development corpus. The manifest contains private labels."""

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import tempfile
import time
from collections import defaultdict
from pathlib import Path

VIDEO = {".avi", ".m4v", ".mkv", ".mov", ".mp4"}
SUB = {".srt", ".vtt", ".idx", ".sub", ".sup"}
PATTERN = re.compile(
    r"(?<![a-z0-9])(?:s(?P<s>\d{1,2})e(?P<e>\d{1,3})(?P<extra>(?:-?e\d{1,3})*)"
    r"|(?P<x>\d{1,2})x(?P<y>\d{1,3})|season\s+(?P<a>\d{1,2})\s+episode\s+(?P<b>\d{1,3}))(?!\d)",
    re.I,
)


def parse(stem):
    matches = list(PATTERN.finditer(stem))
    if len(matches) != 1:
        return None
    m = matches[0]
    tail = stem[m.end() :]
    if re.match(r"\s*[-+&]\s*(?:\d|[es]\d)", tail, re.I):
        return None
    prefix = stem[: m.start()].strip(" .-_")
    year = re.search(r"\((\d{4})\)$", prefix)
    return dict(
        show=prefix[: year.start()].strip() if year else prefix,
        year=int(year[1]) if year else None,
        season=int(m["s"] or m["x"] or m["a"]),
        episodes=[int(m["e"] or m["y"] or m["b"]), *map(int, re.findall(r"\d+", m["extra"] or ""))],
        title=tail.strip(" .-_"),
    )


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, indent=2, ensure_ascii=True, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def inventory(root, output, collection):
    root, output = root.resolve(strict=True), output.resolve()
    if not root.is_dir() or output.is_relative_to(root):
        raise ValueError("Output must be outside the input directory")
    started = time.perf_counter()
    rows, claims = [], defaultdict(list)
    paths = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUB | VIDEO)
    siblings = {p.with_suffix("").as_posix().casefold(): set() for p in paths}
    for p in paths:
        siblings[p.with_suffix("").as_posix().casefold()].add(p.suffix.lower())
    for path in paths:
        rel = path.relative_to(root).as_posix()
        ext = path.suffix.lower()
        kind = "video" if ext in VIDEO else "reference"
        label = parse(path.stem)
        flags = []
        key = hashlib.sha256((collection + "\0" + rel).encode()).hexdigest()
        row = dict(
            file_id=key,
            relative_path=rel,
            kind=kind,
            label=label,
            label_provenance="filename-provisional",
            variant=path.suffix.lower()[1:],
            language=None,
            source=collection,
            flags=flags,
            duration_s=None,
            sha256=None,
            size=None,
        )
        rows.append(row)
        if not label or not label["show"]:
            flags.append("ambiguous-label")
        if label:
            for episode in label["episodes"]:
                claims[
                    (label["show"].casefold(), label["year"], label["season"], episode, kind)
                ].append(row)
        try:
            row["size"] = path.stat().st_size
            with path.open("rb") as stream:
                row["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
        except OSError:
            flags.append("unreadable-or-hash-failed")
        pair = siblings[path.with_suffix("").as_posix().casefold()]
        if ext in {".idx", ".sub"} and not {".idx", ".sub"} <= pair:
            flags.append("incomplete-vobsub")
        if kind == "video":
            if ".srt" not in pair:
                flags.append("missing-exact-srt")
            try:
                info = json.loads(
                    subprocess.check_output(
                        [
                            "ffprobe",
                            "-v",
                            "error",
                            "-show_entries",
                            "format=duration:stream=index,codec_type,codec_name:stream_tags=language",
                            "-of",
                            "json",
                            str(path),
                        ],
                        stderr=subprocess.DEVNULL,
                        timeout=45,
                    )
                )
                duration = float(info["format"]["duration"])
                if not math.isfinite(duration) or duration <= 0:
                    raise ValueError("Invalid duration")
                row.update(duration_s=duration, streams=info.get("streams", []))
            except (OSError, subprocess.SubprocessError, KeyError, ValueError):
                flags.append("invalid-duration-or-probe")
    for group in claims.values():
        if len(group) > 1:
            for row in group:
                if "overlapping-claim" not in row["flags"]:
                    row["flags"].append("overlapping-claim")
    doc = dict(
        version=1, collection=collection, elapsed_s=time.perf_counter() - started, files=rows
    )
    atomic_json(output, doc)
    return doc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--collection", required=True, help="Stable local collection alias")
    args = parser.parse_args()
    manifest = inventory(args.root, args.output, args.collection)
    print(
        len(manifest["files"]),
        "files;",
        sum(bool(f["flags"]) for f in manifest["files"]),
        "flagged",
    )
