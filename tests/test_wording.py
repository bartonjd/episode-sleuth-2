"""Generated dialogue fixtures for imperfect transcripts and extra sampling."""

import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from episodesleuth2.approximate import similar
from episodesleuth2.engine import Engine
from episodesleuth2.library import Library
from episodesleuth2.matching import rank
from episodesleuth2.model import Cue, Track
from episodesleuth2.settings import Settings
from episodesleuth2.subtitles import reference

LINES = (
    "Lanterns shimmer along narrow bridges tonight",
    "Winter birds circle distant mountain shelters",
    "Wooden paddles drift across shallow rivers",
)
NOISY = (
    "Lanterns shimer quietly along narow bridges tonigt",
    "Winter birdss circle distent rocky mountain sheltrs",
    "Wooden padles slowly drift acros shallow rivrs",
)


class Wording(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.stop = Event()
        self.db = Library(self.root / "library.sqlite3")
        path = self.root / "Lights S02E08 - Harbor.srt"
        path.write_text(
            "\n\n".join(f"00:0{i}:01,000 --> 00:0{i}:08,000\n{t}" for i, t in enumerate(LINES))
        )
        self.db.ingest(reference(path, Settings()))

    def track(self, lines):
        return Track(
            "Speech",
            "en",
            tuple(Cue(60000 * i + 1000, 60000 * i + 8000, line) for i, line in enumerate(lines)),
        )

    def test_minor_errors_recovered_across_timed_regions(self):
        audio = self.track(NOISY)
        with self.db.connection(snapshot=True) as db:
            self.assertFalse(rank(db, audio, self.stop, allow_fallback=False))
            hit = rank(db, audio, self.stop)[0]
            self.assertEqual((hit.episode, hit.regions, hit.approximate), (8, 3, True))
            self.assertFalse(rank(db, self.track(NOISY[:1]), self.stop))
            self.assertFalse(rank(db, self.track(NOISY[::-1]), self.stop))

    def test_one_edit_limit(self):
        self.assertTrue(similar("fisher", "fisherx"))
        self.assertTrue(similar("fisher", "fisher"))
        self.assertTrue(similar("fisher", "fusher"))
        self.assertFalse(similar("fisher", "father"))
        self.assertFalse(similar("cat", "bat"))

    def test_identical_year_alias_is_one_candidate_without_deleting_sources(self):
        source = self.root / "Lights S02E08 - Harbor.srt"
        for year in (1998, 2014):
            extra = self.root / f"Lights ({year}) S02E08 - Harbor (1 & 2).en.srt"
            extra.write_bytes(source.read_bytes())
            self.db.ingest(reference(extra, Settings()))
            with self.db.connection(snapshot=True) as db:
                matches = rank(db, self.track(LINES), self.stop)
            if year == 1998:
                self.assertEqual([m.show for m in matches], ["Lights (1998)"])
                self.assertEqual(matches[0].reference_file, extra.name)
                self.assertEqual(len(self.db.entries()), 2)
            else:
                self.assertEqual(len(matches), 3)

    def test_retry_recovers_and_clear_match_skips_retry(self):
        video = self.root / "Unrelated S99E01.mp4"
        video.touch()
        engine = Engine(self.db, Settings(whisper_exe="local"))
        with (
            patch("episodesleuth2.engine.media.extract", return_value=(1200, [], [])),
            patch(
                "episodesleuth2.engine.media.speech",
                side_effect=[self.track(()), self.track(LINES), self.track(LINES)],
            ) as transcribe,
        ):
            for _ in range(2):
                result = next(engine.run("identify", video, self.stop)).result
                self.assertEqual(result.candidates[0].title, "Harbor")
            self.assertEqual(transcribe.call_count, 3)
            self.assertTrue(transcribe.call_args_list[1].kwargs["retry"])

    def test_one_anchor_from_each_speech_pass(self):
        video = self.root / "untitled.mp4"
        video.touch()
        engine = Engine(self.db, Settings(whisper_exe="local"))
        tracks = [Track("Speech", "en", (cue,)) for cue in self.track(LINES[:2]).cues]
        with (
            patch("episodesleuth2.engine.media.extract", return_value=(1200, [], [])),
            patch("episodesleuth2.engine.media.speech", side_effect=tracks),
        ):
            result = next(engine.run("identify", video, self.stop)).result
            self.assertEqual(result.method, "Speech combined")
            self.assertEqual(result.candidates[0].title, "Harbor")
