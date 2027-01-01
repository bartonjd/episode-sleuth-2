"""Exercise the actual desktop entry point against generated subtitle evidence."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from episodesleuth2.library import Library

try:
    from episodesleuth2.desktop import Preferences, QApplication, Window
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    QApplication = None


@unittest.skipIf(QApplication is None, "Requires desktop extra")
class DesktopTests(unittest.TestCase):
    def test_live_library_and_review(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            window = Window(root, Library(root / "library.sqlite3"))
            window.resize(800, 600)
            window.show()
            app.processEvents()
            self.assertEqual(window.tabs.currentIndex(), 1)
            ref = root / "Grove S01E01 - The Observatory.srt"
            ref.write_text(
                "1\n00:00:03,200 --> 00:00:06,900\nLanterns line the orchard path.\n\n"
                "2\n00:01:06,200 --> 00:01:08,500\nCedar branches brush the window.\n"
            )

            def run(job, path):
                window.batch(job, path)
                deadline = time.monotonic() + 15
                while window.worker and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertIsNone(window.worker)

            run("build", ref)
            self.assertEqual(len(window.entries), 1)
            window.tabs.setCurrentIndex(0)
            query = root / "untitled.srt"
            query.write_bytes(ref.read_bytes())
            run("identify", query)
            self.assertEqual(len(window.results), 1)
            self.assertEqual(window.results[0].status, "Review")
            self.assertEqual(window.grid.model().item(0, 2).text(), "Matched")
            self.assertIn("Reference subtitle: " + ref.name, window.details.toPlainText())
            window.use_match()
            self.assertEqual(window.assignment.currentData()["title"], "The Observatory")
            self.assertIn("Lanterns", window.details.toPlainText())
            window.status_filter.setCurrentIndex(2)
            self.assertTrue(window.grid.isRowHidden(0))
            window.status_filter.setCurrentIndex(0)
            window.grid.selectRow(0)
            before = window.grid.width()
            window.resize(1280, 720)
            app.processEvents()
            self.assertGreater(window.grid.width(), before)
            window.resize(800, 600)
            app.processEvents()
            self.assertTrue(window.organize.isVisible())
            if folder := os.environ.get("ES2_TEST_SCREENSHOTS"):
                window.grab().save(str(Path(folder) / "review.png"))
            from episodesleuth2.model import Match, Progress, Result

            def simulated(command, path, stop, progress, **kwargs):
                for i in range(2):
                    lead = Match(
                        1,
                        "Grove",
                        1,
                        1,
                        "Observatory",
                        0.8,
                        4,
                        i * 1500,
                        1,
                        1,
                        "en",
                        (),
                        anchor_span_s=900,
                    )
                    result = Result(
                        str(root / f"{i}.mp4"),
                        "Review",
                        "test",
                        "Speech",
                        1500,
                        candidates=(lead,),
                        reference_s=3000,
                        start_s=i * 1500,
                        end_s=(i + 1) * 1500,
                    )
                    event = Progress(i + 1, 2, result.path, result.reason, result)
                    progress(event)
                    yield event

            with patch("episodesleuth2.desktop.Engine.run", side_effect=simulated):
                run("identify", root)
            window.status_filter.setCurrentIndex(2)
            self.assertFalse(window.grid.isRowHidden(0))
            self.assertEqual(
                {window.grid.model().item(i, 2).text() for i in range(2)},
                {"Part 1 of 2", "Part 2 of 2"},
            )
            window.grid.selectRow(0)
            self.assertIn("subtitle timeline", window.details.toPlainText())
            audit_file = root / "new.html"
            window.tabs.setCurrentIndex(2)
            window.audit_videos.setText(str(root))
            window.audit_subtitles.setText(str(root))
            sample = dict(files=[{}], episodes=[{}], counts={"Full": 1}, names={"Title": 1})
            with (
                patch(
                    "episodesleuth2.desktop.QFileDialog.getSaveFileName",
                    return_value=(str(audit_file), ""),
                ),
                patch("episodesleuth2.desktop.scan", return_value=sample),
            ):
                window.start_audit()
                deadline = time.monotonic() + 10
                while window.worker and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertTrue(window.audit_open.isEnabled())
                self.assertIn("Catalog coverage", window.audit_summary.toPlainText())
                self.assertTrue(audit_file.exists())
                self.assertEqual(len(window.results), 2)
            window.tabs.setCurrentIndex(0)
            editor = Preferences(root, window.settings, window)
            editor.show()
            app.processEvents()
            self.assertEqual(editor.fields["depth"].text(), "1")
            editor.fields["depth"].setValue(3)
            editor.persist()
            self.assertEqual(editor.settings.depth, 3)
            previous = window.library.path
            window.switch_library(root / "other.sqlite3", True)
            self.assertFalse(window.entries)
            self.assertFalse(window.results)
            self.assertFalse(window.export_button.isEnabled())
            self.assertEqual(Path(window.settings.active_library), window.library.path)
            window.switch_library(previous, False)
            self.assertEqual(len(window.entries), 1)
            window.close()
            app.processEvents()
