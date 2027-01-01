import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

from benchmarks.holdout import verified_rows
from episodesleuth2.audit import name_check, quality, recheck, scan, summarize
from episodesleuth2.audit_report import save_report
from episodesleuth2.coverage import annotate_duplicates
from episodesleuth2.engine import Engine
from episodesleuth2.library import Library
from episodesleuth2.model import Cancelled, Match, Result, Track
from episodesleuth2.settings import Settings
from episodesleuth2.subtitles import parse_cues

TEXT = """1
00:00:04,000 --> 00:00:06,000
Lantern light fills the harbor.

2
00:01:12,000 --> 00:01:14,000
Strawberries grow under cedar trees.

3
00:02:24,000 --> 00:02:26,000
Three birds sail beyond the orchard.

4
00:03:54,000 --> 00:03:58,000
Golden sunsets vanish over the ridge.
"""
ENTRIES = [dict(id=1, show="Lighthouse", season=2, episode=4, title="Stars", revision=1)]


def video(path):
    candidate = Match(1, "Lighthouse", 2, 4, "Stars", 0.6, 4, 0, 1, 1, "en", (), anchor_span_s=900)
    return Result(
        path,
        "Review",
        "test",
        "Speech",
        1200,
        candidates=(candidate,),
        generation=1,
        reference_s=1200,
        end_s=1200,
    )


class AuditTests(unittest.TestCase):
    def test_provenance(self):
        record = dict(sha256="a", label_provenance="filename-provisional")
        for doc in [
            {"files": [record]},
            {"verification": "owner-confirmed", "files": [record]},
            {"verification": "owner-confirmed", "files": [dict(sha256="a")] * 2},
        ]:
            with self.assertRaises(ValueError):
                verified_rows(doc)

    def test_name_comparison(self):
        for name, expected in [
            ("Lighthouse - S02E04 - Stars", "Matches"),
            ("Lighthouse - S01E04 - Stars", "Number"),
            ("Lighthouse - S02E04 - Anchor", "Title"),
            ("Lighthouse - S02E05 - Cloud", "Number and title"),
            ("Lighthouse_s02e04_stars", "Formatting"),
            ("neutral", "Check name"),
        ]:
            self.assertEqual(name_check(video(name + ".mp4")), expected)

    def test_no_proposal_from_weak_evidence(self):
        v = video("Lighthouse - S02E04 - Stars.mp4")
        weak = replace(v, candidates=(replace(v.candidates[0], regions=2),))
        for row in [
            weak,
            replace(v, margin=0.01),
            replace(v, conflict=True),
            replace(v, method="Sidecar"),
            replace(v, duration_s=2500),
        ]:
            report = summarize(ENTRIES, [row])
            self.assertFalse(report["files"][0]["proposed"])
            self.assertNotIn("Full", report["counts"])
        self.assertEqual(quality(replace(weak, rechecked=True)), "Full")
        with self.assertRaises(ValueError):
            summarize(ENTRIES, [replace(v, generation=2)])

    def test_complete_parts(self):
        a = replace(video("a.mp4"), duration_s=600, end_s=600)
        b = replace(a, path="b.mp4", start_s=600, end_s=1200)
        result = summarize(ENTRIES, annotate_duplicates([b, a], Event()))
        self.assertEqual(result["counts"], {"Parts complete": 1})
        self.assertFalse(any(f["shared_name"] for f in result["files"]))
        self.assertEqual(summarize(ENTRIES, [a])["counts"], {"Partial": 1})
        self.assertEqual(summarize(ENTRIES, [])["counts"], {"Missing candidate": 1})

    def test_additional_clips(self):
        v = video("a.mp4")
        lead = replace(v.candidates[0], regions=2)
        v = replace(v, candidates=(lead,))
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(Library(Path(tmp) / "lib.db"), Settings(whisper_exe="fixture"))
            with (
                patch("episodesleuth2.audit.media.speech") as speech,
                patch("episodesleuth2.audit.rank") as rank,
            ):
                rank.return_value = (lead,)
                self.assertTrue(recheck(engine, v, Event()).rechecked)
                self.assertEqual(len(speech.call_args.kwargs["windows"]), 5)
                rank.return_value = (replace(lead, episode_id=9),)
                self.assertTrue(recheck(engine, v, Event()).conflict)
                rank.return_value = (replace(lead, offset_s=450),)
                self.assertFalse(recheck(engine, v, Event()).rechecked)

    def test_other_srt_numbers_cannot_change_video_ranking(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            refs = root / "refs"
            refs.mkdir()
            text = TEXT + " " + " ".join(f"fixture{i}" for i in range(450))
            (refs / "Lighthouse S02E04 - Stars.srt").write_text(text)
            (root / "Lighthouse S03E06 - Harbor.srt").write_text(text)
            (root / "unknown.mp4").write_bytes(b"fixture")
            with patch(
                "episodesleuth2.media.extract",
                return_value=(240, [Track("Embedded text", "en", parse_cues(text.encode()))], []),
            ):
                result = scan(root, refs, Settings(), Event())
            self.assertEqual(result["files"][0]["code"], "S02E04")
            self.assertEqual(len(result["episodes"][0]["alternate_numbers"]), 1)

    def test_misleading_names_and_neighbors(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            refs = root / "catalog"
            folder = root / "videos" / "archive" / "deep"
            folder.mkdir(parents=True)
            refs.mkdir()
            ref = refs / "Lighthouse S02E04 - Stars.srt"
            ref.write_text(TEXT)
            (refs / "notes.txt").write_text("[UNCERTAIN] " + ref.name)
            (refs / "Lighthouse S02E05 - Moon.srt").write_text(
                TEXT.replace("Lantern", "Planet")
                .replace("sunsets", "noons")
                .replace("birds", "baskets")
                .replace("grow", "shine")
                .replace("cedar", "walnut")
                .replace("Golden", "Snowy")
            )
            paths = [folder / "Lighthouse S02E05 - Moon.mp4", folder / "unknown.mp4"]
            for p in paths:
                p.write_bytes(b"fixture")
                p.with_suffix(".srt").write_text("misleading")

            def extract(path, settings, stop, *, pending, neighbors):
                self.assertFalse(neighbors)
                return 240, [Track("Embedded text", "en", parse_cues(TEXT.encode()))], []

            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with patch("episodesleuth2.media.extract", side_effect=extract):
                report = scan(root / "videos", refs, Settings(depth=0), Event())
            self.assertEqual({p: p.read_bytes() for p in root.rglob("*") if p.is_file()}, before)
            self.assertEqual(len(report["files"]), 2)
            self.assertTrue(
                all(
                    f["code"] == "S02E04"
                    and f["flagged"]
                    and not f["proposed"]
                    and f["exact_peers"]
                    for f in report["files"]
                )
            )
            self.assertEqual(report["counts"], {"Full": 1, "Missing candidate": 1})

    def test_safe_local_report(self):
        report = summarize(ENTRIES, [video("</script><svg>.mp4")])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.html"
            save_report(report, path, Event())
            self.assertNotIn("</script><svg>", path.read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                save_report(report, path, Event())
            stop = Event()
            stop.set()
            with self.assertRaises(Cancelled):
                save_report(report, path.with_suffix(".json"), stop)
            save_report(report, path.with_suffix(".json"), Event())
            self.assertEqual(json.loads(path.with_suffix(".json").read_text()), report)
