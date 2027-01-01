import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from threading import Event
from unittest.mock import patch

from episodesleuth2.cli import main
from episodesleuth2.engine import Engine, discover
from episodesleuth2.library import Library
from episodesleuth2.model import Cancelled
from episodesleuth2.organize import Journal, preview
from episodesleuth2.settings import Settings, load, save, state_path
from episodesleuth2.subtitles import parse_cues, reference

TEXT = """1
00:00:01,000 --> 00:00:03,050
Copper lanterns shine over the orchard.

2
00:01:24,500 --> 00:01:27,100
An amber compass turns toward the harbor.

3
00:02:12,000 --> 00:02:15,500
Blue ink drips onto the chart.
"""


class Workspace(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.base = Path(root.name)
        self.config = self.base / "state"
        self.lib = Library(self.config / "library.sqlite3")
        self.stop = Event()
        self.path = self.base / "Beacon (2004) - S01E02 - Drift.en.srt"
        self.path.write_text(TEXT, encoding="utf-8")
        self.ref = reference(self.path, Settings())

    def test_settings(self):
        with patch.dict(os.environ, {"EPISODESLEUTH2_CONFIG_DIR": str(self.config)}):
            self.assertEqual(state_path(), self.config.resolve())
        with self.assertRaises(ValueError):
            state_path(self.base / "EpisodeSleuth")
        settings = Settings.parse(
            dict(workers=999, language="bad", depth="-1", extensions=".Mp4 MKV")
        )
        self.assertEqual(
            (settings.workers, settings.language, settings.depth, settings.extensions),
            (32, "auto", -1, ("mp4", "mkv")),
        )
        save(self.config, settings)
        with patch("os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                save(self.config, Settings())
        self.assertEqual(load(self.config), (settings, ""))
        (self.config / "settings.json").write_text("oops")
        defaults, warning = load(self.config)
        self.assertTrue(warning)
        self.assertEqual(defaults, Settings())

    def test_reject_other_database(self):
        other = self.base / "existing.db"
        db = sqlite3.connect(other)
        db.execute("CREATE TABLE media(id INTEGER)")
        db.close()
        before = other.read_bytes()
        with self.assertRaises(ValueError):
            Library(other)
        self.assertEqual(before, other.read_bytes())

    def test_variant_atomicity_and_rebuild(self):
        self.assertEqual(self.lib.ingest(self.ref), "added")
        self.assertEqual(self.lib.ingest(self.ref), "skipped")
        with self.lib.connection(snapshot=True) as reader:
            revision = reader.execute("SELECT revision FROM generation").fetchone()[0]
            self.lib.rebuild(self.stop)
            self.assertEqual(
                reader.execute("SELECT revision FROM generation").fetchone()[0], revision
            )
        self.path.write_text(TEXT.replace("Copper", "Green"))
        changed = reference(self.path, Settings())
        with patch("episodesleuth2.library._index", side_effect=ValueError("cancel")):
            with self.assertRaises(ValueError):
                self.lib.ingest(changed, True)
        with self.lib.connection(snapshot=True) as db:
            self.assertEqual(
                db.execute("SELECT digest FROM variants").fetchone()[0], self.ref.digest
            )
            self.assertGreater(db.execute("SELECT count(*) FROM postings").fetchone()[0], 0)
        self.assertEqual(self.lib.ingest(changed, True), "reindexed")
        self.path.unlink()
        self.lib.rebuild(self.stop)
        self.stop.set()
        with self.assertRaises(Cancelled):
            self.lib.rebuild(self.stop)
        self.assertEqual(len(self.lib.entries()), 1)

    def test_import_snapshot(self):
        path = self.base / "legacy.sqlite"
        legacy = sqlite3.connect(path)
        legacy.execute("""CREATE TABLE media(id,title,year,season,episode,episode_title,
                          source,duration_seconds,duration_source)""")
        legacy.executemany(
            "INSERT INTO media VALUES(?,?,?,?,?,?,?,?,?)",
            [
                (1, "Beacon", 2004, 1, 2, "Edited", str(self.path), 120, "manual"),
                (2, "Beacon", 2004, 1, 3, "Missing", "missing.srt", 120, "manual"),
            ],
        )
        legacy.commit()
        legacy.close()
        before = path.read_bytes()
        report = self.lib.import_legacy(path, self.base, self.stop)
        self.assertEqual(report, {"rows": 2, "rebuilt": 1, "skipped": 0, "missing": [2]})
        self.assertEqual(before, path.read_bytes())
        entry = self.lib.entries()[0]
        self.assertEqual(
            (entry["duration_s"], entry["duration_source"], entry["title"]),
            (120, "manual", "Edited"),
        )
        with self.assertRaises(ValueError):
            self.lib.import_legacy(path, self.base, self.stop)

    def test_cache_isolation_and_single_region(self):
        self.lib.ingest(self.ref)
        engine = Engine(self.lib, Settings())
        query = self.base / "unknown.srt"
        query.write_text(TEXT)

        def identify():
            return next(engine.run("identify", query, self.stop)).result

        self.assertFalse(identify().cached)
        self.assertTrue(identify().cached)
        self.lib.rebuild(self.stop)
        self.assertFalse(identify().cached)
        query.write_text(TEXT.split("\n\n")[0])
        result = identify()
        self.assertFalse(result.cached)
        self.assertFalse(result.candidates)
        self.assertEqual(result.status, "Review")

    def test_library_edits_revision_and_removal(self):
        self.lib.ingest(self.ref)
        selected = self.lib.entries()
        with self.assertRaises(ValueError):
            self.lib.change(selected)
        self.lib.change(
            selected, edit={"title": "Edited", "duration_s": 200, "season": 3}, confirmed=True
        )
        with self.assertRaises(ValueError):
            self.lib.change(selected, confirmed=True)
        self.lib.rebuild(self.stop)
        current = self.lib.entries()[0]
        self.assertEqual(
            (
                current["title"],
                current["duration_s"],
                current["duration_source"],
                current["season"],
            ),
            ("Edited", 200, "manual", 3),
        )
        self.lib.change([current], confirmed=True)
        self.assertEqual(self.lib.entries(), [])
        self.assertTrue(self.path.is_file())
        with self.lib.connection(snapshot=True) as db:
            for table in ("cues", "variants", "shows", "postings"):
                self.assertEqual(db.execute("SELECT count(*) FROM " + table).fetchone()[0], 0)

    def test_gpu_failure_retries_cpu(self):
        from episodesleuth2.media import speech

        calls = []

        def helper(args, stop, *rest, **kw):
            if args[0] == "ffmpeg":
                return
            if "-dev" in args:
                calls.append("gpu")
                raise RuntimeError("simulated GPU failure")
            self.assertIn("-ng", args)
            calls.append("cpu")
            for index, arg in enumerate(args):
                if arg == "-of":
                    Path(args[index + 1] + ".txt").write_text("Generated evidence")

        with patch("episodesleuth2.media.helper", side_effect=helper):
            result = speech(
                self.path,
                200,
                Settings(whisper_exe=str(self.path), whisper_model=str(self.path)),
                self.stop,
            )
        self.assertEqual(
            (calls, len(result.cues), result.backend), (["gpu", "cpu"], 5, "CPU (GPU fallback)")
        )

    def test_reconcile_interruption_keeps_files(self):
        self.lib.ingest(self.ref)
        journal = Journal(self.lib)
        plan = preview(self.path, self.base / "dest", self.lib.entries()[0])
        key = journal.execute(plan, self.stop, confirmed=True)
        journal._state(key, "published")
        self.assertEqual(journal.reconcile(self.stop), {key: "completed"})
        journal._state(key, "reversing")
        plan.target.write_bytes(b"replacement")
        self.assertEqual(journal.reconcile(self.stop), {key: "inspect"})
        self.assertEqual(plan.target.read_bytes(), b"replacement")
        self.assertTrue(self.path.is_file())

    def test_vtt_metadata_and_multiple_claims(self):
        vtt = self.base / "Beacon.1x02.Drift.fr.vtt"
        vtt.write_text("WEBVTT\n\n00:01.000 --> 00:04.000 align:start\n<i>Light</i>\n")
        ref = reference(vtt, Settings())
        self.assertEqual((ref.language, ref.season, ref.episode), ("fr", 1, 2))
        self.assertEqual(ref.cues[0].text, "<i>Light</i>")
        with self.assertRaises(ValueError):
            reference(self.base / "Beacon S01E02-E03.srt", Settings())
        with self.assertRaises(ValueError):
            parse_cues(b"no cues")

    def test_leakage_and_uncertainty(self):
        self.lib.ingest(self.ref)
        second = self.base / "Beacon (2004) - S01E02 - Another.srt"
        second.write_text(TEXT.replace("amber", "orange"))
        self.lib.ingest(reference(second, Settings()))
        self.assertEqual(self.lib.entries()[0]["variants"], 2)
        query = self.base / "Misleading S09E01.srt"
        query.write_text(TEXT)
        engine = Engine(self.lib, Settings())
        result = next(engine.run("identify", query, self.stop)).result
        self.assertEqual(
            (result.status, result.confidence, len(result.candidates)), ("Review", None, 1)
        )
        self.assertEqual(result.candidates[0].episode, 2)
        self.assertEqual(result.candidates[0].regions, 3)
        decoy = self.base / "Unknown S02E07.srt"
        decoy.write_text(TEXT)
        self.lib.ingest(reference(decoy, Settings()))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--config-dir", str(self.config), "identify", str(query)]), 0)
        data = json.loads(out.getvalue())[0]
        self.assertEqual(data["margin"], 0)
        self.assertIn("Close alternatives", data["reason"])
        self.assertNotIn("Copper", out.getvalue())
        query.write_text("00:00:00,000 --> 00:00:02,000\nVast violet satellite\n")
        self.assertFalse(next(engine.run("identify", query, self.stop)).result.candidates)

    def test_reference_naming_is_independent_of_video_filename(self):
        from episodesleuth2.cli import export
        from episodesleuth2.model import Track
        from episodesleuth2.organize import proposed_name

        self.lib.ingest(self.ref)
        engine = Engine(self.lib, Settings())
        for name in ("Wrong Show S05E21 - Other.mp4", "no-title.mkv"):
            path = self.base / name
            path.touch()
            with patch(
                "episodesleuth2.engine.media.extract",
                return_value=(160, [Track("Embedded", "en", self.ref.cues)], []),
            ):
                result = next(engine.run("identify", path, self.stop)).result
            self.assertEqual(result.finding, "Matched")
            self.assertEqual(result.candidates[0].reference_file, self.path.name)
            self.assertEqual(proposed_name(result), "Beacon (2004) - S01E02 - Drift" + path.suffix)
            self.assertEqual(
                export(result)["proposed_name"],
                preview(path, self.base, self.lib.entries()[0]).target.name,
            )
            self.assertEqual(result.cached, path.suffix == ".mkv")
            self.assertTrue(path.exists())

    def test_depth_and_fault_isolation(self):
        folder = self.base / "files"
        (folder / "one/two").mkdir(parents=True)
        for loc in (folder, folder / "one", folder / "one/two"):
            (loc / "clip.MP4").write_bytes(b"")
        self.assertEqual(
            [len(discover(folder, ("mp4",), d, self.stop)) for d in (0, 1, -1)], [1, 2, 3]
        )
        with patch("episodesleuth2.engine.media.extract", side_effect=ValueError("corrupt")):
            events = list(Engine(self.lib, Settings()).run("identify", folder, self.stop))
        self.assertEqual(len(events), 2)
        self.assertTrue(all(e.result.status == "Review" and "corrupt" in e.detail for e in events))

    def test_safe_copy_move_undo(self):
        self.lib.ingest(self.ref)
        journal = Journal(self.lib)
        for mode in ("copy", "move", "rename"):
            src = self.base / "sample.mp4"
            src.write_bytes(b"generated fixture")
            plan = preview(src, self.base / "dest", self.lib.entries()[0], mode)
            with self.assertRaises(ValueError):
                journal.execute(plan, self.stop)
            key = journal.execute(plan, self.stop, confirmed=True)
            self.assertEqual(src.exists(), mode == "copy")
            self.assertEqual(plan.target.read_bytes(), b"generated fixture")
            journal.undo(key, self.stop, confirmed=True)
            self.assertTrue(src.exists())
            self.assertFalse(plan.target.exists())
            self.assertEqual(journal.history()[0]["state"], "reverted")

    def test_rename_canonicalizes_preview_parent(self):
        self.lib.ingest(self.ref)
        nested = self.base / "nested"
        nested.mkdir()
        alias = nested / ".." / self.path.name
        plan = preview(alias, self.base, self.lib.entries()[0], "rename")
        self.assertEqual(plan.target.parent, self.base.resolve())
        self.assertEqual(plan.source, self.path.resolve())
        journal = Journal(self.lib)
        key = journal.execute(plan, self.stop, confirmed=True)
        journal.undo(key, self.stop, confirmed=True)
        self.assertEqual(self.path.read_text(), TEXT)

    def test_race_cancel_and_changed_target(self):
        self.lib.ingest(self.ref)
        journal = Journal(self.lib)
        plan = preview(self.path, self.base / "dest", self.lib.entries()[0])
        plan.target.parent.mkdir(parents=True)
        plan.target.write_bytes(b"unrelated")
        with self.assertRaises(FileExistsError):
            journal.execute(plan, self.stop, confirmed=True)
        self.assertEqual(plan.target.read_bytes(), b"unrelated")
        plan.target.unlink()
        self.stop.set()
        with self.assertRaises(Cancelled):
            journal.execute(plan, self.stop, confirmed=True)
        self.stop.clear()
        key = journal.execute(plan, self.stop, confirmed=True)
        plan.target.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            journal.undo(key, self.stop, confirmed=True)
        self.assertEqual(plan.target.read_bytes(), b"changed")
        self.assertTrue(self.path.exists())
