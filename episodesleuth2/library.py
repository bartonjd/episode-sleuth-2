"""Independent SQLite library. Each operation owns its connection and snapshot."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from threading import Event

from .model import Cue, Reference, checkpoint
from .subtitles import bigrams

APP_ID = 0x45533231
SCHEMA = 1
INDEX_VERSION = 1
DDL = """
CREATE TABLE IF NOT EXISTS shows(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, normalized TEXT NOT NULL, year INTEGER NOT NULL,
 UNIQUE(normalized,year));
CREATE TABLE IF NOT EXISTS episodes(
 id INTEGER PRIMARY KEY, show_id INTEGER NOT NULL REFERENCES shows(id),
 season INTEGER NOT NULL, episode INTEGER NOT NULL, title TEXT NOT NULL,
 duration_s REAL, duration_source TEXT, UNIQUE(show_id,season,episode));
CREATE TABLE IF NOT EXISTS variants(
 id INTEGER PRIMARY KEY, episode_id INTEGER NOT NULL REFERENCES episodes(id) ON DELETE CASCADE,
 origin TEXT NOT NULL UNIQUE, digest TEXT NOT NULL, language TEXT NOT NULL,
 format TEXT NOT NULL, imported TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(episode_id,digest,language));
CREATE TABLE IF NOT EXISTS cues(
 variant INTEGER NOT NULL REFERENCES variants(id) ON DELETE CASCADE,
 seq INTEGER NOT NULL, start INTEGER NOT NULL, end INTEGER NOT NULL, text TEXT NOT NULL,
 PRIMARY KEY(variant,seq)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS generation(
 id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, algorithm INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS postings(
 gram TEXT NOT NULL, variant INTEGER NOT NULL REFERENCES variants(id) ON DELETE CASCADE,
 seq INTEGER NOT NULL, PRIMARY KEY(gram,variant,seq)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS postings_variant ON postings(variant);
"""


def _index(db, variant, cues):
    db.executemany(
        "INSERT OR IGNORE INTO postings VALUES(?,?,?)",
        ((gram, variant, seq) for gram, seq in bigrams(cues)),
    )


class Library:
    def __init__(self, path: Path):
        self.path = path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.name.casefold() in {"fingerprint.db", "fingerprints.db"}:
            raise ValueError("Use a separate v2 library")
        with self.connection() as db:
            app = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            existing = db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
            if (existing and app != APP_ID) or app not in (0, APP_ID) or version not in (0, SCHEMA):
                raise ValueError("Incompatible library. Select an EpisodeSleuth 2 database.")
            db.execute("PRAGMA journal_mode=WAL")
            if not existing:
                db.executescript(f"""BEGIN IMMEDIATE;
                    PRAGMA application_id={APP_ID};
                    PRAGMA user_version={SCHEMA};
                    {DDL}
                    INSERT OR IGNORE INTO generation VALUES(1,0,{INDEX_VERSION});
                    COMMIT;""")
            elif db.execute("SELECT algorithm FROM generation").fetchone()[0] != INDEX_VERSION:
                self.rebuild(Event())
            db.executescript("""
                CREATE TABLE IF NOT EXISTS decisions(
                    evidence_key TEXT PRIMARY KEY, revision INTEGER NOT NULL,
                    policy TEXT NOT NULL, result TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS legacy_import(
                    origin TEXT PRIMARY KEY, imported TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    rows_read INTEGER NOT NULL, missing INTEGER NOT NULL);
            """)

    @contextmanager
    def connection(self, *, write=False, snapshot=False):
        db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("BEGIN IMMEDIATE")
            elif snapshot:
                db.execute("PRAGMA query_only=ON")
                db.execute("BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def ingest(self, ref: Reference, overwrite=False) -> str:
        with self.connection(write=True) as db:
            return self._ingest(db, ref, overwrite)

    def _ingest(self, db, ref, overwrite):
        origin = str(ref.path)
        old = db.execute(
            "SELECT id,episode_id,digest FROM variants WHERE origin=?", (origin,)
        ).fetchone()
        if old and not overwrite:
            if old["digest"] != ref.digest:
                raise ValueError("Reference changed. Choose reindex to replace it.")
            return "skipped"
        key = (ref.show.casefold(), ref.year or 0)
        db.execute(
            "INSERT OR IGNORE INTO shows(name,normalized,year) VALUES(?,?,?)", (ref.show, *key)
        )
        show = db.execute("SELECT id FROM shows WHERE normalized=? AND year=?", key).fetchone()[0]
        identity = (show, ref.season, ref.episode)
        length = max(c.end for c in ref.cues) / 1000
        db.execute(
            """INSERT OR IGNORE INTO episodes(show_id,season,episode,title,duration_s,duration_source)
                       VALUES(?,?,?,?,?,'subtitle')""",
            (*identity, ref.title, length),
        )
        episode = db.execute(
            "SELECT id FROM episodes WHERE show_id=? AND season=? AND episode=?", identity
        ).fetchone()[0]
        if old and episode != old["episode_id"]:
            raise ValueError("This source already belongs to a different episode")
        duplicate = db.execute(
            "SELECT id FROM variants WHERE episode_id=? AND digest=? AND language=?",
            (episode, ref.digest, ref.language),
        ).fetchone()
        if duplicate and (not old or old["id"] != duplicate[0]):
            if old:
                raise ValueError("Another source already supplies this variant")
            return "skipped"
        if old:
            db.execute("DELETE FROM variants WHERE id=?", (old["id"],))
        variant = db.execute(
            """INSERT INTO variants(episode_id,origin,digest,language,format)
                                VALUES(?,?,?,?,?)""",
            (episode, origin, ref.digest, ref.language, ref.path.suffix.lower()),
        ).lastrowid
        db.executemany(
            "INSERT INTO cues VALUES(?,?,?,?,?)",
            ((variant, i, c.start, c.end, c.text) for i, c in enumerate(ref.cues)),
        )
        _index(db, variant, ref.cues)
        db.execute(
            """UPDATE episodes SET duration_s=(SELECT max(end)/1000.0 FROM cues
                         JOIN variants ON variant=variants.id WHERE episode_id=?)
                         WHERE id=? AND duration_source='subtitle'""",
            (episode, episode),
        )
        db.execute("UPDATE generation SET revision=revision+1")
        return "reindexed" if old else "added"

    def import_legacy(self, source: Path, source_root: Path, stop: Event) -> dict:
        """Read a consistent, explicit v1 snapshot and rebuild solely from verified local files."""
        import hashlib

        from .subtitles import parse_cues

        origin = source.resolve(strict=True)
        folder = source_root.resolve(strict=True)
        if origin == self.path or not folder.is_dir():
            raise ValueError("Choose a v1 snapshot and a trusted subtitle directory")
        legacy = sqlite3.connect(origin.as_uri() + "?mode=ro", uri=True)
        legacy.row_factory = sqlite3.Row
        try:
            legacy.execute("PRAGMA query_only=ON")
            legacy.execute("BEGIN")
            columns = {r[1] for r in legacy.execute("PRAGMA table_info(media)")}
            if not {"title", "season", "episode", "source"} <= columns:
                raise ValueError("This snapshot has no compatible v1 media table")
            rows = [dict(r) for r in legacy.execute("SELECT * FROM media")]
        finally:
            legacy.close()
        report = {"rows": len(rows), "rebuilt": 0, "skipped": 0, "missing": []}
        with self.connection(write=True) as db:
            if db.execute("SELECT 1 FROM legacy_import WHERE origin=?", (str(origin),)).fetchone():
                raise ValueError("This snapshot has already been imported")
            for row in rows:
                checkpoint(stop)
                path = Path(row["source"] or "")
                if not path.is_absolute():
                    path = folder / path
                path = path.resolve()
                if (
                    not path.is_relative_to(folder)
                    or not path.is_file()
                    or path.suffix.lower() not in (".srt", ".vtt")
                    or row["season"] is None
                    or row["episode"] is None
                ):
                    report["missing"].append(row.get("id"))
                    continue
                data = path.read_bytes()
                ref = Reference(
                    path,
                    hashlib.sha256(data).hexdigest(),
                    row.get("show_title") or row["title"],
                    row.get("year"),
                    row["season"],
                    row["episode"],
                    row.get("episode_title") or "",
                    row.get("language") or "und",
                    parse_cues(data),
                )
                action = self._ingest(db, ref, False)
                if action == "skipped":
                    report["skipped"] += 1
                    continue
                if row.get("duration_source") == "manual" and row.get("duration_seconds"):
                    db.execute(
                        """UPDATE episodes SET duration_source='manual',duration_s=?
                               WHERE id=(SELECT episode_id FROM variants WHERE origin=?)
                               AND duration_source!='manual'""",
                        (row["duration_seconds"], str(path)),
                    )
                report["rebuilt"] += 1
            checkpoint(stop)
            db.execute(
                "INSERT INTO legacy_import(origin,rows_read,missing) VALUES(?,?,?)",
                (str(origin), len(rows), len(report["missing"])),
            )
        return report

    def rebuild(self, stop: Event):
        # WAL readers see the prior index until this transaction commits in full.
        with self.connection(write=True) as db:
            checkpoint(stop)
            db.execute("DELETE FROM postings")
            for row in db.execute("SELECT id FROM variants"):
                checkpoint(stop)
                cues = tuple(
                    Cue(*r)
                    for r in db.execute(
                        "SELECT start,end,text FROM cues WHERE variant=? ORDER BY seq", (row[0],)
                    )
                )
                _index(db, row[0], cues)
            checkpoint(stop)
            db.execute("UPDATE generation SET revision=revision+1,algorithm=?", (INDEX_VERSION,))

    def change(self, entries, *, edit=None, confirmed=False):
        """Edit one or remove selected entries from the index. Never touch source files."""
        if not confirmed or not entries or (edit is not None and len(entries) != 1):
            raise ValueError("Confirm the selected library entries")
        with self.connection(write=True) as db:
            revision = db.execute("SELECT revision FROM generation").fetchone()[0]
            if any(e["revision"] != revision for e in entries):
                raise ValueError("Library changed. Refresh and check your selection.")
            if edit is None:
                db.executemany("DELETE FROM episodes WHERE id=?", [(e["id"],) for e in entries])
            else:
                original = entries[0]
                fields = {**original, **edit}
                title, name = fields["title"].strip(), fields["show"].strip()
                year = fields["year"] or 0
                if not name or not 0 <= year <= 9999 or not 0 <= fields["season"] <= 999:
                    raise ValueError("Check show name, year and season")
                if not 0 <= fields["episode"] <= 9999 or not 0 < fields["duration_s"] <= 86400:
                    raise ValueError("Check episode number and duration (1-86400 seconds)")
                key = name.casefold(), year
                db.execute(
                    "INSERT OR IGNORE INTO shows(name,normalized,year) VALUES(?,?,?)", (name, *key)
                )
                show_id = db.execute(
                    "SELECT id FROM shows WHERE normalized=? AND year=?", key
                ).fetchone()[0]
                source = "manual" if "duration_s" in edit else original["duration_source"]
                try:
                    db.execute(
                        """UPDATE episodes SET show_id=?,season=?,episode=?,title=?,
                               duration_s=?,duration_source=? WHERE id=?""",
                        (
                            show_id,
                            fields["season"],
                            fields["episode"],
                            title,
                            fields["duration_s"],
                            source,
                            original["id"],
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise ValueError(
                        "This episode number already exists in the selected show"
                    ) from exc
            db.execute(
                "DELETE FROM shows WHERE NOT EXISTS (SELECT 1 FROM episodes WHERE show_id=shows.id)"
            )
            db.execute("UPDATE generation SET revision=revision+1")
            db.execute("DELETE FROM decisions")

    def entries(self) -> list[dict]:
        with self.connection(snapshot=True) as db:
            return [
                dict(row)
                for row in db.execute("""
                SELECT e.id,s.name AS show,NULLIF(s.year,0) AS year,e.season,e.episode,e.title,
                       (SELECT revision FROM generation) AS revision,
                       sum((SELECT count(*) FROM postings WHERE variant=v.id)) AS postings,
                       e.duration_s,e.duration_source,count(v.id) AS variants,
                       group_concat(DISTINCT v.language) AS languages
                FROM episodes e JOIN shows s ON e.show_id=s.id JOIN variants v ON v.episode_id=e.id
                GROUP BY e.id ORDER BY s.normalized,s.year,e.season,e.episode""")
            ]
