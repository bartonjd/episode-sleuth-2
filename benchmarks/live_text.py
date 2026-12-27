"""Benchmark complete embedded-caption paths with warm library and uncached decisions."""

import argparse
import json
import math
import sqlite3
import statistics
import subprocess
import time
from collections import Counter
from pathlib import Path

from benchmarks.acquire import ffmpeg
from benchmarks.evaluate import corpus, samples
from benchmarks.retrieval import Index, bins, cues


class FtsRanker:
    def __init__(self, variants):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE VIRTUAL TABLE sections USING fts5(words, episode UNINDEXED)")
        self.db.executemany(
            "INSERT INTO sections VALUES (?,?)",
            ((" ".join(words), ep) for _, ep, timed in variants for _, words in bins(timed)),
        )
        self.db.commit()

    def rank(self, regions):
        scores = Counter()
        for _, tokens in regions:
            items = sorted(set(tokens), key=lambda w: (-len(w), w))[:12]
            if not items:
                continue
            query = " OR ".join('"' + word.replace('"', '""') + '"' for word in items)
            hits = self.db.execute(
                "SELECT episode,rank FROM sections WHERE sections MATCH ? ORDER BY rank LIMIT 32",
                (query,),
            )
            seen = set()
            for ep, rank in hits:
                if ep not in seen:
                    scores[ep] -= rank
                    seen.add(ep)
        return [ep for ep, _ in scores.most_common(32)]


def identify(path, ranker):
    # The query adapter uses paths only for decoding. The ranking interface takes timed words.
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=index,codec_name",
                "-of",
                "json",
                str(path),
            ],
            timeout=30,
        )
    )
    track = next(
        s["index"]
        for s in info["streams"]
        if s["codec_name"] in {"eia_608", "mov_text", "subrip", "webvtt"}
    )
    raw = ffmpeg(["-i", str(path), "-map", f"0:{track}", "-c:s", "srt", "-f", "srt", "pipe:1"])
    regions = samples(cues(raw.decode("utf-8-sig")), float(info["format"]["duration"]))
    if isinstance(ranker, FtsRanker):
        return ranker.rank(regions)
    return ranker.rank(regions)[1]


def main(a):
    variants, _, queries = corpus(a.collection)
    expected = {fid: ep for fid, ep, _ in queries}
    paths = sorted(a.queries.glob("*.mp4"))
    if {p.stem for p in paths} != set(expected):
        raise ValueError("Neutral copies must correspond to the manifest")
    for kind in ("positional", "fts5"):
        t = time.perf_counter()
        ranker = Index(variants, "word") if kind == "positional" else FtsRanker(variants)
        build = time.perf_counter() - t
        for i in range(3):
            elapsed = []
            right = 0
            t = time.perf_counter()
            for path in paths:
                file_start = time.perf_counter()
                ranked = identify(path, ranker)
                elapsed.append(time.perf_counter() - file_start)
                right += ranked[:1] == [expected[path.stem]]
            print(
                json.dumps(
                    dict(
                        method=kind,
                        run=i + 1,
                        build_s=build,
                        wall_s=time.perf_counter() - t,
                        top1=right,
                        files=len(paths),
                        p50_s=statistics.median(elapsed),
                        p95_s=sorted(elapsed)[math.ceil(0.95 * len(elapsed)) - 1],
                    )
                ),
                flush=True,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--collection", nargs=2, action="append", required=True)
    p.add_argument("--queries", type=Path, required=True)
    main(p.parse_args())
