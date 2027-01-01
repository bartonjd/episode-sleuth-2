"""Generated fixtures only. Real codec trials are recorded separately."""

import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from episodesleuth2 import media
from episodesleuth2.engine import Engine
from episodesleuth2.library import Library
from episodesleuth2.model import Cancelled, Track
from episodesleuth2.settings import Settings
from episodesleuth2.subtitles import parse_cues, reference, words

A = """00:00:02,000 --> 00:00:05,500
Northern winds brush the lighthouse.

00:01:04,000 --> 00:01:06,000
A little boat is stranded.
"""
B = """00:00:01,000 --> 00:00:03,000
Yellow apples fill our baskets.

00:01:03,000 --> 00:01:06,000
Dappled leaves turn orange.
"""
STYLE = r"""[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Comment: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,Ignore this
Dialogue: 0,0:00:02.25,0:00:05.50,Default,,0,0,0,,{\i1}Northern winds\Nbrush the lighthouse.
Dialogue: 0,0:01:04.00,0:01:06.00,Default,,0,0,0,,A little boat, is stranded.
"""


def stream(i, codec, **extra):
    return dict(index=i, codec_type="subtitle", codec_name=codec, **extra)


class Acquisition(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.video = self.root / "unknown.01.mkv"
        self.video.touch()
        self.stop = Event()
        self.lib = Library(self.root / "test.sqlite3")
        self.settings = Settings(language="en")
        self.engine = Engine(self.lib, self.settings)
        for i, data in enumerate((A, B), 1):
            source = self.root / f"Harbor S01E0{i}.srt"
            source.write_text(data)
            self.lib.ingest(reference(source, self.settings))
        self.streams = [stream(0, "subrip")]
        probe = patch.object(
            media, "probe", return_value={"streams": self.streams, "format": {"duration": 90}}
        )
        probe.start()
        self.addCleanup(probe.stop)

    def identify(self):
        return next(self.engine.run("identify", self.video, self.stop)).result

    def test_conflicting_neighbor_and_language(self):
        for tag in ("en.sdh", "fr", "forced", "en.commentary", "extra"):
            self.video.with_suffix(f".{tag}.srt").write_text(B)
        with patch.object(media, "helper", return_value=A.encode()):
            result = self.identify()
        self.assertEqual(result.status, "Review")
        self.assertIn("Conflicting", result.reason)
        self.assertEqual(result.finding, "Conflict")
        self.assertEqual(result.candidates[0].episode, 1)
        self.assertEqual(len(result.sources), 2)
        self.assertIn("S01E02", result.sources[1])

    def test_forced_commentary_and_bad_neighbor(self):
        self.streams[:] = [
            stream(0, "subrip", disposition={"forced": 1}),
            stream(1, "subrip", tags={"title": "Director commentary"}),
            stream(2, "subrip", disposition={"comment": 1}),
        ]
        self.video.with_suffix(".srt").write_text("broken")
        self.video.with_suffix(".eng.ass").write_text(STYLE)
        with patch.object(media, "helper", side_effect=AssertionError):
            result = self.identify()
        self.assertEqual(result.method, "Sidecar")
        self.assertIn("No valid timed", result.reason)
        self.assertIn("belongs to this video", result.reason)
        self.assertEqual(result.candidates[0].episode, 1)

    def test_styled_import(self):
        for ext in ("ass", "ssa"):
            path = self.root / f"River S01E01.{ext}"
            path.write_text(STYLE)
            event = next(self.engine.run("build", path, self.stop))
            self.assertIn(event.detail, ("added", "skipped"))
            cues = parse_cues(path.read_bytes())
            self.assertEqual(len(cues), 2)
            self.assertEqual(cues[0].start, 2250)
            self.assertIn("boat,", cues[1].text)
            self.assertEqual(
                words(cues[0].text), ["northern", "winds", "brush", "the", "lighthouse"]
            )

    def test_bitmap_deferred_and_retried(self):
        self.streams.insert(0, stream(3, "hdmv_pgs_subtitle"))
        with (
            patch.object(media, "helper", return_value=A.encode()),
            patch.object(media, "_bitmap") as ocr,
        ):
            self.assertEqual(self.identify().method, "Embedded subrip")
            ocr.assert_not_called()
        track = Track("Bitmap OCR", "en", parse_cues(B.encode()), "Tesseract CPU")
        with (
            patch.object(media, "helper", return_value=A.split("\n\n")[0].encode()),
            patch.object(media, "_bitmap", return_value=track) as ocr,
        ):
            result = self.identify()
            ocr.assert_called_once()
        self.assertEqual(result.candidates[0].episode, 2)
        self.assertEqual(result.method, "Bitmap OCR")
        self.assertFalse(result.cached)

    def test_missing_half_and_cancel(self):
        path = self.video.with_suffix(".idx")
        path.touch()
        with self.assertRaisesRegex(ValueError, "pair"):
            media.extract(path, self.settings, self.stop)
        path.with_suffix(".sub").touch()
        self.assertEqual(media._paired(path.with_suffix(".sub")), path)
        self.stop.set()
        with self.assertRaises(Cancelled):
            media.extract(self.video, self.settings, self.stop)

    def test_shared_opening_and_ending_are_insufficient_for_dense_text(self):
        def episode(topic):
            return "\n\n".join(
                f"00:{i:02d}:00,000 --> 00:{i:02d}:05,000\n"
                + (
                    "Common opening and theme"
                    if i == 0
                    else "Closing credits and names"
                    if i == 11
                    else f"{topic}{i} {topic}valley{i} {topic}mountain{i} {topic}shore{i}"
                )
                for i in range(12)
            )

        ref = self.root / "Grove S01E05.srt"
        ref.write_text(episode("blue"))
        self.lib.ingest(reference(ref, self.settings))
        query = self.root / "neutral.srt"
        query.write_text(episode("green"))
        result = next(self.engine.run("identify", query, self.stop)).result
        self.assertFalse(result.candidates)
        query.write_text(episode("blue"))
        result = next(self.engine.run("identify", query, self.stop)).result
        self.assertGreaterEqual(result.candidates[0].regions, 9)

    def test_series_phrases_cannot_supply_all_dense_anchors(self):
        def episode(topic):
            return "\n\n".join(
                f"00:{i:02d}:00,000 --> 00:{i:02d}:05,000\n"
                f"Shared{i} phrase{i} repeated{i} {topic}north{i} {topic}south{i} {topic}west{i}"
                for i in range(12)
            )

        for i, topic in enumerate(("blue", "green", "orange"), 1):
            ref = self.root / f"Grove S01E0{i}.srt"
            ref.write_text(episode(topic))
            self.lib.ingest(reference(ref, self.settings))
        query = self.root / "unknown.srt"
        query.write_text(episode("silver"))
        self.assertFalse(next(self.engine.run("identify", query, self.stop)).result.candidates)
        query.write_text(episode("green"))
        lead = next(self.engine.run("identify", query, self.stop)).result.candidates[0]
        self.assertEqual((lead.show, lead.episode), ("Grove", 2))
