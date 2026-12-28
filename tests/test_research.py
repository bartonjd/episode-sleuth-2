import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.retrieval import Index, cues
from tools.build_benchmark_manifest import atomic_json, inventory, parse


class ManifestTests(unittest.TestCase):
    def test_names(self):
        for name in (
            "Sample (1997) - S02E03 - Oak",
            "Sample (1997) - 2x03 - Oak",
            "Sample (1997) - Season 2 Episode 3 - Oak",
        ):
            self.assertEqual(
                parse(name), dict(show="Sample", year=1997, season=2, episodes=[3], title="Oak")
            )
        self.assertEqual(parse("Sample S02E03-E04 - Part II")["episodes"], [3, 4])
        for name in ("unknown", "Show S01E02 S02E03", "Show S01E02-05"):
            self.assertIsNone(parse(name))

    def test_read_only_flags_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src = base / "input"
            src.mkdir()
            for name in (
                "Show S01E01.srt",
                "Show S01E01 alt.srt",
                "unknown.idx",
                "Show S01E03.mp4",
            ):
                (src / name).write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                inventory(src, src / "out.json", "sample")
            with patch("subprocess.check_output", side_effect=OSError()):
                doc = inventory(src, base / "one.json", "sample")
                again = inventory(src, base / "two.json", "sample")
            rows = doc["files"]
            self.assertEqual(rows, again["files"])
            self.assertEqual(len({row["file_id"] for row in rows}), 4)
            flags = {flag for r in rows for flag in r["flags"]}
            self.assertTrue(
                {
                    "ambiguous-label",
                    "overlapping-claim",
                    "missing-exact-srt",
                    "invalid-duration-or-probe",
                    "incomplete-vobsub",
                }
                <= flags
            )
            self.assertTrue(all(r["label_provenance"] == "filename-provisional" for r in rows))

    def test_atomic_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            atomic_json(path, {"previous": True})
            with self.assertRaises(ValueError):
                atomic_json(path, {"invalid": float("nan")})
            self.assertEqual(json.loads(path.read_text()), {"previous": True})
            self.assertEqual(list(Path(tmp).iterdir()), [path])


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.windows = [
            (24, ["coral", "apples", "glisten"]),
            (120, ["seven", "drums", "echo"]),
            (240, ["elm", "leaves", "flutter"]),
        ]
        self.index = Index(
            [
                ("v1", "a", self.windows),
                ("v2", "a", self.windows),
                (
                    "v3",
                    "b",
                    [
                        (t, ws)
                        for (t, _), (_, ws) in zip(
                            self.windows, reversed(self.windows), strict=True
                        )
                    ],
                ),
            ],
            "word",
        )

    def test_timing_beats_reordered_decoy(self):
        _, ranks, support = self.index.rank(self.windows)
        self.assertEqual(ranks[0], "a")
        self.assertEqual(support["a"][0], 3)
        self.assertEqual(ranks.count("a"), 1)

    def test_no_unknown_or_single_region_verification(self):
        self.assertFalse(self.index.rank([(0, ["synthetic", "absent"])])[1])
        self.assertFalse(self.index.rank(self.windows[:1])[1])

    def test_parse_timed_text(self):
        self.assertEqual(
            cues("1\r\n00:01:02,500 --> 00:01:04,000\r\n<i>Red</i> leaves [wind]"),
            [(62.5, ["red", "leaves"])],
        )


if __name__ == "__main__":
    unittest.main()
