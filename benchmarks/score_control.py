"""Score pinned v1 predictions against separately verified private file identities."""

import argparse
import json
import math
import sqlite3
import statistics
from pathlib import Path


def score(database, results, truth):
    records = json.loads(truth.read_text())["files"]
    expected = {r["file_id"]: r for r in records}
    rows = json.loads(results.read_text())
    if len(rows) != len(expected) or {Path(r["filename"]).stem for r in rows} != set(expected):
        raise ValueError("Control and truth file sets differ")
    conn = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    correct = accepted = wrong_accept = 0
    elapsed = []
    try:
        for row in rows:
            truth_label = expected[Path(row["filename"]).stem]["label"]
            guess = row["episode_id"]
            sources = conn.execute(
                "SELECT source FROM media WHERE title=? AND episode_title=? "
                "AND printf('S%02dE%02d',season,episode)=?",
                (row["title"], row["episode_title"], guess),
            ).fetchall()
            match = False
            if len(sources) == 1:
                from tools.build_benchmark_manifest import parse

                label = parse(Path(sources[0][0]).stem)
                fields = ("show", "year", "season", "episodes")
                match = bool(label) and all(label[k] == truth_label[k] for k in fields)
            correct += match
            accepted += not row["needs_review"]
            wrong_accept += not match and not row["needs_review"]
            elapsed.append(row["elapsed_s"])
    finally:
        conn.close()
    return dict(
        n=len(rows),
        top1=correct,
        accepted=accepted,
        review=len(rows) - accepted,
        wrong_accept=wrong_accept,
        wrong_per_all=wrong_accept / len(rows),
        wrong_per_accepted=wrong_accept / accepted if accepted else None,
        p50_s=statistics.median(elapsed),
        p95_s=sorted(elapsed)[math.ceil(0.95 * len(rows)) - 1],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("database", "results", "truth"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(score(args.database, args.results, args.truth), indent=2))
