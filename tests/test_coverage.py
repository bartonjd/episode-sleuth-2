import random
import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from threading import Event
from unittest.mock import patch

from benchmarks.phonetic import anchored
from episodesleuth2.alignment import align, caption_offsets
from episodesleuth2.cli import export
from episodesleuth2.coverage import annotate_duplicates
from episodesleuth2.model import Cancelled, Match, Result
from episodesleuth2.passages import retry_times


def row(name, start, end):
    lead = Match(
        3,
        "Signal",
        1,
        4,
        "Lantern",
        0.6,
        5,
        start,
        1,
        9,
        "en",
        (),
        anchor_span_s=(end - start) * 0.6,
    )
    return Result(
        name,
        "Review",
        "test",
        "Speech",
        end - start,
        candidates=(lead,),
        reference_s=3000,
        start_s=start,
        end_s=end,
    )


class IndependentTests(unittest.TestCase):
    def test_activity(self):
        rng = random.Random(132)
        cues = [(t, t + rng.randint(450, 3400)) for t in range(0, 1800000, 4100)]
        reference = [(a + 1050000, b + 1050000) for a, b in cues]
        self.assertEqual(caption_offsets(cues, reference, 1800, 1, Event()), [1050] * 5)
        self.assertEqual(align(0, 120, 1, 240, Event()), (0, 0))
        bits = rng.getrandbits(360)
        self.assertEqual(align(bits, 360, bits << 345, 1000, Event()), (1, 345))

    def test_control_windows(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE cues(start, text, variant)")
            db.execute("INSERT INTO cues VALUES(372000,'lantern river stone basket',9)")
            db.execute("INSERT INTO cues VALUES(372000,'cloud forest dragon tiger',10)")
            c = row("a", 0, 1000).candidates[0]
            self.assertEqual(
                retry_times(db, [c, replace(c, variant=10)], 1000), [170, 372, 570, 770, 970]
            )

    def test_disputed_word(self):
        self.assertTrue(anchored(["river", "philip", "island"], ["river", "fillip", "island"]))
        self.assertFalse(anchored(["river", "philip", "island"], ["river", "fillip", "cove"]))

    def test_exact(self):
        with tempfile.TemporaryDirectory() as root:
            rows = []
            for i, data in enumerate([b"123", b"321", b"123"]):
                path = Path(root) / str(i)
                path.write_bytes(data)
                rows.append(row(str(path), 0, 3000))
            with patch("episodesleuth2.coverage.audio_offsets", return_value=[]):
                output = annotate_duplicates(rows, Event())
            self.assertEqual(
                [r.finding for r in output], ["Exact copy", "Same coverage", "Exact copy"]
            )
            stop = Event()
            stop.set()
            with self.assertRaises(Cancelled):
                annotate_duplicates(rows, stop)

    @patch("episodesleuth2.coverage.audio_offsets", return_value=[])
    def test_chain(self, _):
        rows = [row("z", 2000, 3000), row("b", 0, 1010), row("c", 990, 2010), row("d", 0, 3000)]
        output = annotate_duplicates(rows, Event())
        self.assertEqual([r.part for r in output], [3, 1, 2, 0])
        self.assertEqual(output[-1].finding, "Combined")
        self.assertFalse(any(r.duplicate for r in output))
        for other in [
            row("x", 800, 3000),
            row("x", 1350, 3000),
            replace(row("x", 1010, 3000), generation=2),
            replace(row("x", 1010, 3000), conflict=True),
            replace(row("x", 1010, 3000), margin=0.01),
        ]:
            self.assertFalse(any(r.part for r in annotate_duplicates([rows[1], other], Event())))
        self.assertEqual(annotate_duplicates([row("a", 0, 155)], Event())[0].finding, "Partial")

    @patch("episodesleuth2.coverage.audio_offsets", return_value=[-1, 2])
    def test_two_parts_and_whole(self, _):
        rows = [row("middle.mp4", 0, 1510), row("first.mp4", 1495, 3000), row("last.mp4", 0, 3000)]
        output = annotate_duplicates(rows, Event())
        self.assertEqual([r.finding for r in output], ["Part", "Part", "Combined"])
        self.assertEqual(output[0].audio_checks, 2)
        self.assertTrue(export(output[0])["proposed_name"].endswith("Lantern - Part 1.mp4"))
        self.assertEqual(export(output[1])["part"], 2)
        self.assertEqual(output[0].status, "Review")

    def test_clustered_hits_do_not_number_a_part(self):
        a, b = row("a", 0, 1500), row("b", 1500, 3000)
        b = replace(b, candidates=(replace(b.candidates[0], anchor_span_s=80),))
        self.assertFalse(any(r.part for r in annotate_duplicates([a, b], Event())))
