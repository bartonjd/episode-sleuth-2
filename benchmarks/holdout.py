"""Measure embedded-text retrieval with and without each true episode in a RAM snapshot."""

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from threading import Event

from episodesleuth2.engine import POLICY
from episodesleuth2.matching import rank
from episodesleuth2.media import extract
from episodesleuth2.settings import Settings


def measure(db, folder, rows):
    paths = {
        p.stem: p
        for p in folder.iterdir()
        if p.is_file() and not p.is_symlink() and p.suffix.lower() == ".mp4"
    }
    if not rows or len(paths) != len(rows) or set(paths) != {r["file_id"] for r in rows}:
        raise ValueError("Provide exactly one neutral MP4 per verified file ID")
    stop = Event()
    top = unknown = n = 0
    for row in rows:
        path = paths[row["file_id"]]
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != row["sha256"]:
                raise ValueError("File differs from verified manifest")
        _, tracks, _ = extract(path, Settings(), stop)
        tracks = [t for t in tracks if t.method.startswith("Embedded ")]
        if len(tracks) != 1:
            raise ValueError("This experiment requires exactly one embedded text track")
        ranked = rank(db, tracks[0], stop)
        label = row["label"]
        if len(label["episodes"]) != 1:
            raise ValueError("Use single-episode labels")
        ids = db.execute(
            """SELECT e.id FROM episodes e JOIN shows s ON s.id=e.show_id
             WHERE s.normalized=? AND e.season=? AND e.episode=? AND (? IS NULL OR s.year=?)""",
            (
                label["show"].casefold(),
                label["season"],
                label["episodes"][0],
                label.get("year"),
                label.get("year"),
            ),
        ).fetchall()
        if len(ids) != 1:
            raise ValueError("Unique canonical identity required")
        key = ids[0][0]
        top += int(bool(ranked) and ranked[0].episode_id == key)
        db.execute("SAVEPOINT holdout")
        try:
            db.execute("DELETE FROM episodes WHERE id=?", (key,))
            if db.execute("SELECT 1 FROM variants WHERE episode_id=?", (key,)).fetchone():
                raise RuntimeError("Variant leakage into holdout")
            unknown += int(bool(rank(db, tracks[0], stop)))
        finally:
            db.execute("ROLLBACK TO holdout")
            db.execute("RELEASE holdout")
        n += 1
    return {"policy": POLICY, "files": n, "full_top1": top, "withheld_suggestions": unknown}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("library", "queries", "verified"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    rows = json.loads(args.verified.read_text(encoding="utf-8-sig"))["files"]
    with closing(sqlite3.connect(":memory:")) as db:
        uri = args.library.resolve(strict=True).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as src:
            src.backup(db)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        print(json.dumps(measure(db, args.queries, rows)))


if __name__ == "__main__":
    main()
