"""Native Qt M2 spike with generated rows and a pending/cancelled worker."""

import argparse
import json
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase, QRawFont
from PySide6.QtWidgets import (
    QApplication,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


def main(output, font):
    app = QApplication([])
    if font:
        font_id = QFontDatabase.addApplicationFont(str(font.resolve(strict=True)))
        families = QFontDatabase.applicationFontFamilies(font_id)
        if not families:
            raise ValueError("Cannot load the selected UI test font")
        app.setFont(QFont(families[0], 10))
    window = QWidget()
    window.setWindowTitle("EpisodeSleuth 2 - Qt prototype")
    layout = QVBoxLayout(window)
    form = QFormLayout()
    depth = QSpinBox()
    depth.setValue(12)
    depth.setAccessibleName("Scan depth")
    form.addRow("Scan depth", depth)
    layout.addLayout(form)
    grid = QTableWidget(1000, 2)
    grid.setHorizontalHeaderLabels(["Candidate episode", "Status"])
    grid.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    grid.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
    grid.setWordWrap(False)
    for row in range(grid.rowCount()):
        grid.setItem(row, 0, QTableWidgetItem("Long synthetic title " * 8 + str(row)))
        grid.setItem(row, 1, QTableWidgetItem("Review"))
    layout.addWidget(grid, 1)
    state = QLabel("Ready")
    cancel = QPushButton("Cancel")
    start = QPushButton("Identify")
    actions = QHBoxLayout()
    for control in (state, start, cancel):
        actions.addWidget(control)
    layout.addLayout(actions)
    cancel.setEnabled(False)

    def transition(busy):
        start.setEnabled(not busy)
        cancel.setEnabled(busy)
        state.setText("Processing" if busy else "Cancelled")

    start.clicked.connect(lambda: transition(True))
    cancel.clicked.connect(lambda: transition(False))
    window.resize(800, 600)
    window.show()
    app.processEvents()
    actual_scale = window.devicePixelRatioF()
    report = []
    for width, height in ((800, 600), (1280, 720), (1920, 1080), (800, 600)):
        window.resize(width, height)
        app.processEvents()
        report.append(
            dict(
                width=window.width(),
                height=window.height(),
                grid=grid.height(),
                fits=layout.contentsRect().contains(cancel.geometry())
                and grid.geometry().bottom() < cancel.geometry().top(),
                numeric=depth.text() == "12"
                and QRawFont.fromFont(depth.font()).supportsCharacter("1")
                and depth.fontMetrics().horizontalAdvance("12") < depth.width() - 20,
            )
        )
    start.click()
    before = time.perf_counter()
    QTimer.singleShot(30, cancel.click)
    QTimer.singleShot(150, app.quit)
    app.exec()
    output.parent.mkdir(parents=True, exist_ok=True)
    window.grab().save(str(output.with_suffix(".png")))
    summary = dict(
        layout=report,
        scale=actual_scale,
        platform=app.platformName(),
        state=state.text(),
        rows=grid.rowCount(),
        loop_s=time.perf_counter() - before,
    )
    output.write_text(json.dumps(summary, indent=2))
    assert all(r["fits"] and r["numeric"] for r in report)
    assert report[2]["grid"] > report[0]["grid"] and state.text() == "Cancelled"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font", type=Path, help="Local TrueType font for offscreen rendering")
    args = parser.parse_args()
    main(args.output, args.font)
