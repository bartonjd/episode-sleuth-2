"""Windowed entry point for private PyInstaller builds."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from episodesleuth2.desktop import Window, launch

if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke-test"]:
        app = QApplication(sys.argv[:1])

        def verify():
            ok = any(isinstance(w, Window) and w.isVisible() for w in app.topLevelWidgets())
            app.exit(0 if ok else 1)

        with TemporaryDirectory() as root:
            QTimer.singleShot(600, verify)
            raise SystemExit(launch(Path(root)))
    raise SystemExit(launch())
