"""Verified development controls, separated by evidence source and episode availability."""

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
from episodesleuth2.model import Cue, Track
from episodesleuth2.settings import Settings


def verified_rows(document):
    rows = document["files"]
    if document.get("verification") != "owner-confirmed" or any(
        r.get("label_provenance", "owner-confirmed") != "owner-confirmed" for r in rows
    ):
        raise ValueError("Supply a separate owner-confirmed truth set, never a filename inventory")
    if not rows or len({r["sha256"] for r in rows}) != len(rows):
        raise ValueError("Use one record per distinct verified recording")
    return rows


def measure(db, folder, rows, speech=None):
    paths = {
        p.stem: p
        for p in folder.iterdir()
        if p.is_file() and not p.is_symlink() and p.suffix.lower() == ".mp4"
    }
    if not rows or len(paths) != len(rows) or set(paths) != {r["file_id"] for r in rows}:
        raise ValueError("Provide exactly one neutral MP4 per verified file ID")
    stop = Event()
    top = unknown = wrong = n = 0
    if speech is not None and set(speech["files"]) != set(paths):
        raise ValueError("Speech sample IDs differ from the verified query set")
    for row in rows:
        path = paths[row["file_id"]]
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != row["sha256"]:
                raise ValueError("File differs from verified manifest")
        if speech is None:
            _, tracks, _ = extract(path, Settings(), stop, neighbors=False)
            tracks = [t for t in tracks if t.method.startswith("Embedded ")]
        else:
            samples = speech["files"][row["file_id"]]["regions"]
            tracks = [
                Track(
                    "Speech",
                    "en",
                    tuple(
                        Cue(round(t * 1000), round(t * 1000) + 12000, text) for t, text in samples
                    ),
                )
            ]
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
        wrong += int(bool(ranked) and ranked[0].episode_id != key)
        db.execute("SAVEPOINT holdout")
        try:
            # Remove alternate IDs carrying identical reference bytes, too.
            db.execute(
                """DELETE FROM episodes WHERE id IN
                (SELECT episode_id FROM variants WHERE digest IN
                  (SELECT digest FROM variants WHERE episode_id=?))""",
                (key,),
            )
            if db.execute("SELECT 1 FROM variants WHERE episode_id=?", (key,)).fetchone():
                raise RuntimeError("Variant leakage into holdout")
            unknown += int(bool(rank(db, tracks[0], stop)))
        finally:
            db.execute("ROLLBACK TO holdout")
            db.execute("RELEASE holdout")
        n += 1
    return {
        "policy": POLICY,
        "scope": "verified development",
        "source": speech["method"] if speech else "embedded",
        "files": n,
        "full_top1": top,
        "wrong_top1": wrong,
        "unresolved": n - top - wrong,
        "withheld_suggestions": unknown,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("library", "queries", "verified"):
        p.add_argument(name, type=Path)
    p.add_argument("--speech", type=Path, help="Saved speech regions keyed by verified file IDs")
    args = p.parse_args()
    rows = verified_rows(json.loads(args.verified.read_text(encoding="utf-8-sig")))
    speech = json.loads(args.speech.read_text(encoding="utf-8-sig")) if args.speech else None
    with closing(sqlite3.connect(":memory:")) as db:
        uri = args.library.resolve(strict=True).as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as src:
            src.backup(db)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        print(json.dumps(measure(db, args.queries, rows, speech)))


if __name__ == "__main__":
    main()
