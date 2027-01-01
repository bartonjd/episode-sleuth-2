"""Join provisional labels only after ranking. Write private per-file observations."""

import argparse
import hashlib
import json
import math
import statistics
import time
from collections import Counter
from pathlib import Path

from benchmarks.retrieval import WORDS, Index, cues


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def episode(row):
    info = row["label"]
    key = [info["show"].casefold(), info["year"], info["season"], info["episodes"]]
    return hashlib.sha256(json.dumps(key).encode()).hexdigest()


def samples(timed, duration):
    regions = []
    for fraction in (0.1, 0.3, 0.5, 0.7, 0.9):
        t = duration * fraction
        words = [word for start, tokens in timed if t <= start < t + 12 for word in tokens]
        if words:
            regions.append((t, words))
    return regions


def corpus(collection):
    variants, texts, queries = [], {}, []
    for manifest, root in collection:
        for row in read(Path(manifest))["files"]:
            if row["flags"] or not row["label"]:
                raise ValueError("Resolve manifest flags before this experiment")
            ep = episode(row)
            if row["kind"] == "video":
                queries.append((row["file_id"], ep, row["duration_s"]))
            elif row["variant"] == "srt":
                src = (Path(root) / row["relative_path"]).resolve(strict=True)
                if not src.is_relative_to(Path(root).resolve()):
                    raise ValueError("Invalid reference path")
                data = src.read_bytes()
                if hashlib.sha256(data).hexdigest() != row["sha256"]:
                    raise ValueError("Reference has changed since inventory")
                try:
                    text = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = data.decode("cp1252", errors="replace")
                timed = cues(text)
                if not timed:
                    raise ValueError("Reference has no parseable cues")
                variants.append((row["file_id"], ep, timed))
                texts[ep] = timed
    return variants, texts, queries


def run(args):
    output = args.output.resolve()
    if output.exists() or any(
        output.is_relative_to(Path(root).resolve()) for _, root in args.collection
    ):
        raise ValueError("Use a fresh private report outside all corpus directories")
    variants, texts, queries = corpus(args.collection)
    artifacts = [read(p) for p in args.acquisition]
    summaries, observations = [], []
    for channel in args.channels:
        start = time.perf_counter()
        index = Index(variants, channel)
        build = time.perf_counter() - start
        query_episodes = {ep for _, ep, _ in queries}
        unknown_index = Index([v for v in variants if v[1] not in query_episodes], channel)
        for artifact in [None, *artifacts]:
            source = artifact["method"] if artifact else "same-reference"
            counts = Counter()
            controls = Counter()
            latencies = []
            total = 0
            for file_id, truth, duration in queries:
                acq = 0
                if artifact:
                    row = artifact["files"][file_id]
                    acq = row["seconds"]
                    if "srt" in row:
                        timed = cues(row["srt"])
                        counts["same_normalized_sequence"] += [
                            w for _, ws in timed for w in ws
                        ] == [w for _, ws in texts[truth] for w in ws]
                        regions = samples(timed, duration)
                    else:
                        regions = [
                            (t, WORDS.findall(s.casefold())) for t, s in row.get("regions", [])
                        ]
                else:
                    regions = samples(texts[truth], duration)
                start = time.perf_counter()
                short, ranked, support = index.rank(regions)
                latency = time.perf_counter() - start
                # Development-only ablations. No production probability or acceptance rule.
                _, first_two, _ = index.rank(regions[:2])
                controls["first_two_top1"] += first_two[:1] == [truth]
                _, unknown_ranks, _ = unknown_index.rank(regions)
                controls["withheld_library_returns_candidate"] += bool(unknown_ranks)
                # Filtering after top-K is approximate; explicitly count it separately.
                controls["other_episode_has_timed_support"] += any(ep != truth for ep in ranked)
                latencies.append(latency * 1000)
                total += acq + latency
                counts["retrieval_top1"] += short[:1] == [truth]
                counts["recall32"] += truth in short
                counts["provisional_label_agreement"] += ranked[:1] == [truth]
                observations.append(
                    dict(
                        file=file_id,
                        source=source,
                        channel=channel,
                        shortlist=short,
                        ranking=ranked,
                        support=support,
                        seconds=latency,
                    )
                )
            summaries.append(
                dict(
                    channel=channel,
                    source=source,
                    label_scope="same-reference control" if not artifact else "provisional only",
                    files=len(queries),
                    episodes=len(texts),
                    variants=len(variants),
                    build_s=round(build, 3),
                    **counts,
                    p50_rank_ms=round(statistics.median(latencies), 2),
                    **controls,
                    p95_rank_ms=round(sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1], 2),
                    acquisition_plus_rank_s=(
                        None if artifact and "cold_batch_s" in artifact else round(total, 3)
                    ),
                )
            )
    args.output.write_text(json.dumps(dict(summary=summaries, observations=observations)))
    for s in summaries:
        print(json.dumps(s))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--collection", action="append", nargs=2, required=True, metavar=("MANIFEST", "ROOT")
    )
    p.add_argument("--acquisition", type=Path, action="append", default=[])
    p.add_argument(
        "--channels",
        nargs="+",
        choices=["word", "phonetic", "char"],
        default=["word", "phonetic", "char"],
    )
    p.add_argument("--output", type=Path, required=True)
    run(p.parse_args())
