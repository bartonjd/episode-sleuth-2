"""Desktop presentation. Only the GUI thread mutates widgets."""

import json
import sqlite3
import sys
import time
from dataclasses import replace
from pathlib import Path
from threading import Event

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .audit import scan
from .audit_report import save_report
from .cli import export, write_csv
from .coverage import annotate_duplicates
from .engine import Engine
from .library import Library
from .model import Cancelled, Progress
from .organize import Journal, part_title, preview, proposed_name
from .settings import LANGUAGES, Settings, library_path, load, save, state_path

FINDINGS = (
    "All",
    "Matched",
    "Part",
    "Combined",
    "Same coverage",
    "Exact copy",
    "Overlap",
    "Partial",
    "Full length",
    "Shared title",
    "Conflict",
    "Close call",
    "Sidecar only",
    "No match",
    "Error",
)


def coverage_lines(row):
    def clock(t):
        minutes, seconds = divmod(round(t), 60)
        return f"{minutes}:{seconds:02d}"

    lines = []
    if row.exact_peers:
        lines.append("Identical file bytes (SHA-256): " + " | ".join(row.exact_peers))
    if row.end_s > row.start_s:
        label = (
            f"Part {row.part} of {row.parts}"
            if row.part
            else row.relationship or "Estimated coverage"
        )
        lines.append(
            f"{label}   {clock(row.start_s)} - {clock(row.end_s)} of {clock(row.reference_s)} on the subtitle timeline"
        )
    if row.caption_checks:
        lines.append(f"Caption timing agrees in {row.caption_checks} of 5 sections")
    if row.audio_checks:
        lines.append(
            f"Audio aligned in {row.audio_checks} of 3 excerpts with {Path(row.compared_with).name}"
        )
    if row.relationship == "Same coverage":
        lines.append("Similar span on the same subtitle. Editions and quality can differ.")
    return lines


def button(text, callback, primary=False):
    control = QPushButton(text)
    control.setProperty("primary", primary)
    control.clicked.connect(callback)
    return control


def row(*widgets):
    layout = QHBoxLayout()
    for w in widgets:
        if w is None:
            layout.addStretch()
        else:
            layout.addWidget(w)
    return layout


def table(labels):
    view = QTableView()
    view.setModel(QStandardItemModel(0, len(labels), view))
    view.model().setHorizontalHeaderLabels(labels)
    view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
    view.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(33)
    view.setShowGrid(False)
    view.setAlternatingRowColors(True)
    view.setSortingEnabled(True)
    view.setWordWrap(False)
    header = view.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    header.setMinimumSectionSize(64)
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    return view


def append(view, values, data):
    cells = [QStandardItem(str(v)) for v in values]
    for item in cells:
        item.setToolTip(item.text())
    cells[0].setData(data, Qt.ItemDataRole.UserRole)
    view.model().appendRow(cells)


def selected(view):
    idx = view.currentIndex()
    return idx.siblingAtColumn(0).data(Qt.ItemDataRole.UserRole) if idx.isValid() else None


class Worker(QThread):
    update = Signal(object)
    outcome = Signal(str)

    def __init__(self, task, parent):
        super().__init__(parent)
        self.stop = Event()
        self.task = task

    def run(self):
        try:
            message = self.task(self.stop, self.update.emit)
        except Cancelled:
            message = "Cancelled"
        except Exception as exc:
            message = f"Error: {exc}"
        self.outcome.emit(message)


class Preferences(QDialog):
    def __init__(self, root, settings, parent):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.active_library = settings.active_library
        self.resize(600, 425)
        self.root = root
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        self.fields = {}
        for title, keys in [
            ("Scanning", ("depth", "extensions", "workers", "language", "theme")),
            ("Speech", ("backend", "whisper_exe", "whisper_model")),
            ("Bitmap subtitles", ("ocr_exe", "ocr_data")),
        ]:
            page = QWidget()
            form = QFormLayout(page)
            form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            tabs.addTab(page, title)
            for key in keys:
                value = getattr(settings, key)
                choices = {
                    "language": LANGUAGES,
                    "backend": ("auto", "cpu", "vulkan0", "vulkan1"),
                    "theme": ("auto", "light", "dark"),
                }
                if key in choices:
                    widget = QComboBox()
                    widget.addItems(choices[key])
                    widget.setCurrentText(value)
                elif isinstance(value, int):
                    widget = QSpinBox()
                    widget.setMinimumWidth(126)
                    widget.setRange(-1, 100) if key == "depth" else widget.setRange(0, 32)
                    widget.setValue(value)
                    if key == "workers":
                        widget.setSpecialValueText("Auto")
                    else:
                        widget.setSpecialValueText("All subfolders")
                else:
                    widget = QLineEdit(", ".join(value) if key == "extensions" else value)
                    if key.endswith(("_exe", "_model", "_data")):
                        action = widget.addAction(
                            self.style().standardIcon(self.style().StandardPixmap.SP_DirOpenIcon),
                            QLineEdit.ActionPosition.TrailingPosition,
                        )
                        action.setToolTip("Browse")
                        action.triggered.connect(
                            lambda _=False, w=widget, d=key == "ocr_data": self.browse(w, d)
                        )
                self.fields[key] = widget
                label = {
                    "depth": "Subfolder depth",
                    "whisper_exe": "whisper.cpp executable",
                    "whisper_model": "Local model",
                    "ocr_exe": "Tesseract executable",
                    "ocr_data": "Language data folder",
                }.get(key, key.replace("_", " ").capitalize())
                widget.setAccessibleName(label)
                form.addRow(label, widget)
            if title == "Speech":
                note = QLabel(
                    "Optional local whisper.cpp model. Auto tries Vulkan device 0 and retries on CPU if unavailable."
                )
                note.setWordWrap(True)
                form.addRow(note)
        path = QLineEdit(str(root / "settings.json"))
        path.setReadOnly(True)
        path.setAccessibleName("Settings file")
        layout.addWidget(path)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.persist)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def browse(self, widget, directory):
        path = (
            QFileDialog.getExistingDirectory(self)
            if directory
            else QFileDialog.getOpenFileName(self)[0]
        )
        if path:
            widget.setText(str(Path(path)))

    def persist(self):
        values = {"active_library": self.active_library}
        for key, w in self.fields.items():
            if isinstance(w, QComboBox):
                values[key] = w.currentText()
            elif isinstance(w, QSpinBox):
                values[key] = w.value()
            else:
                values[key] = w.text()
        self.settings = Settings.parse(values)
        try:
            save(self.root, self.settings)
        except OSError as exc:
            QMessageBox.warning(self, "Could not save settings", str(exc))
            return
        self.accept()


class Window(QMainWindow):
    def __init__(self, root: Path, library: Library):
        super().__init__()
        self.root = root
        self.library = library
        self.settings, warning = load(root)
        self.worker = None
        self.closing = False
        self.controls = []
        self.results = []
        self.entries = []
        self.setWindowTitle("EpisodeSleuth 2")
        self.setMinimumSize(800, 600)
        self.resize(1110, 745)
        body = QWidget()
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(20, 16, 20, 12)
        brand = QLabel("EpisodeSleuth 2")
        brand.setObjectName("brand")
        self.summary = QLabel()
        preferences = button("Settings", self.preferences)
        self.controls.append(preferences)
        layout.addLayout(row(brand, None, self.summary, preferences))
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        identify = self.page("Identify")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter by file or episode")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        self.status_filter = QComboBox()
        self.status_filter.setAccessibleName("Filter by match result")
        self.status_filter.addItems(FINDINGS)
        self.status_filter.currentIndexChanged.connect(self.filter)
        self.export_button = button("Export...", self.export_results)
        self.export_button.setEnabled(False)
        identify.addLayout(
            row(
                self.search,
                self.status_filter,
                self.pick("File", False, False),
                self.pick("Folder", False, True),
                self.export_button,
            )
        )
        self.split = QSplitter(Qt.Orientation.Vertical)
        self.grid = table(["Video", "Subtitle match", "Result", "Evidence"])
        self.grid.setColumnWidth(2, 148)
        self.grid.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.grid.setColumnWidth(3, 145)
        self.grid.selectionModel().currentChanged.connect(self.inspect)
        self.split.addWidget(self.grid)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName("Local evidence")
        self.details.setPlaceholderText(
            "Select a file to compare dialogue, timing and alternative episodes."
        )
        self.split.addWidget(self.details)
        self.split.setSizes([340, 155])
        identify.addWidget(self.split, 1)
        self.assignment = QComboBox()
        self.assignment.setAccessibleName("Manual episode selection")
        self.assignment.setMinimumContentsLength(18)
        self.assignment.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.mode = QComboBox()
        self.mode.addItems(["Copy", "Move", "Rename"])
        self.mode.setAccessibleName("File operation")
        self.organize = button("Preview...", self.preview)
        self.controls.append(self.organize)
        use_match = button("Use subtitle", self.use_match)
        use_match.setToolTip("Select the matched library entry for preview. No files will change.")
        self.controls.append(use_match)
        identify.addLayout(row(use_match, self.assignment, self.mode, self.organize))
        reference = self.page("Library")
        self.show_title = QLineEdit()
        self.show_title.setPlaceholderText("Optional show title")
        self.overwrite = QCheckBox("Reindex existing")
        reference.addLayout(
            row(
                self.show_title,
                self.overwrite,
                self.pick("Add file", True, False),
                self.pick("Add folder", True, True),
            )
        )
        self.catalog = table(["Show", "Number", "Title", "Minutes", "Sources", "Type", "Postings"])
        self.catalog.setSelectionMode(QTableView.SelectionMode.ExtendedSelection)
        for col, width in ((1, 95), (3, 85), (4, 80), (5, 80), (6, 90)):
            self.catalog.setColumnWidth(col, width)
        self.catalog.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        reference.addWidget(self.catalog, 1)
        rebuild = button("Rebuild index", self.rebuild)
        self.controls.append(rebuild)
        self.location = QLineEdit(str(self.library.path))
        self.location.setReadOnly(True)
        self.location.setAccessibleName("Active library")
        actions = [
            button("Edit...", self.edit_entry),
            button("Remove selected...", lambda: self.remove_entries(False)),
            button("Remove show...", lambda: self.remove_entries(True)),
        ]
        switch = [
            button("Open...", lambda: self.choose_library(False)),
            button("New...", lambda: self.choose_library(True)),
        ]
        self.controls.extend(actions + switch)
        reference.addLayout(row(*actions, None, rebuild))
        reference.addLayout(row(self.location, *switch))
        audit = self.page("Season Audit")
        intro = QLabel(
            "Compare all video subfolders with one series' trusted subtitle catalog. "
            "Audio and embedded captions identify the recordings. Video filenames are checked afterwards. "
            "The report leaves your media and library unchanged."
        )
        intro.setWordWrap(True)
        audit.addWidget(intro)
        self.audit_videos = QLineEdit()
        self.audit_subtitles = QLineEdit()
        for field, label in [
            (self.audit_videos, "Video folder"),
            (self.audit_subtitles, "Subtitle catalog"),
        ]:
            field.setPlaceholderText(label)
            field.setAccessibleName(label)
            browse = button(label + "...", lambda checked=False, f=field: self.audit_folder(f))
            self.controls.extend([browse, field])
            audit.addLayout(row(field, browse))
        run_audit = button("Run Season Audit...", self.start_audit, True)
        self.audit_open = button("Open report", self.open_audit)
        self.audit_open.setEnabled(False)
        self.controls.append(run_audit)
        audit.addLayout(row(run_audit, self.audit_open, None))
        self.audit_summary = QPlainTextEdit()
        self.audit_summary.setReadOnly(True)
        self.audit_summary.setPlaceholderText(
            "Save a new interactive HTML report to review subtitles, missing candidates, exact copies and name differences."
        )
        audit.addWidget(self.audit_summary, 1)
        history = self.page("History")
        self.operations = table(["Destination", "Mode", "State", "Created"])
        self.operations.setColumnWidth(3, 185)
        history.addWidget(self.operations)
        undo = button("Preview undo...", self.undo)
        reconcile = button("Check interrupted operations", self.reconcile)
        self.controls.extend([undo, reconcile])
        history.addLayout(row(reconcile, None, undo))
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        self.tabs.addTab(self.log, "Log")
        self.status = QLabel("Ready")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(140)
        self.progress.hide()
        self.cancel = button("Cancel", self.stop)
        self.cancel.setEnabled(False)
        layout.addLayout(row(self.status, self.progress, self.cancel))
        self.apply_theme()
        self.refresh()
        if not self.entries:
            self.tabs.setCurrentIndex(1)
            self.message("Add trusted SRT or WebVTT files to start your library.")
        if warning:
            self.message(warning)

    def apply_theme(self):
        dark = self.settings.theme == "dark" or (
            self.settings.theme == "auto"
            and QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        )
        bg, panel, fg, line, alternate = (
            ("#121a23", "#1b2734", "#f1f6fb", "#3a495c", "#202e3d")
            if dark
            else ("#f3f6f9", "#ffffff", "#172941", "#ced8e2", "#f5f8fb")
        )
        self.setStyleSheet(f"""
        QWidget {{background:{bg};color:{fg};font-size:14px;}}
        QLabel#brand {{font-size:22px;font-weight:700;}}
        QLineEdit,QPlainTextEdit,QComboBox,QSpinBox,QTableView {{background:{panel};
           alternate-background-color:{alternate};border:1px solid {line};border-radius:5px;
           padding:5px;selection-background-color:#16558c;selection-color:white;}}
        QHeaderView::section {{background:{bg};color:{fg};border:0;padding:7px;font-weight:600;}}
        QPushButton {{border:1px solid {line};border-radius:5px;background:{panel};padding:7px 13px;}}
        QPushButton[primary="true"],QPushButton:hover {{background:#09665f;color:white;}}
        QPushButton:disabled {{color:#8291a1;background:{bg};}}
        QPushButton:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus {{border:2px solid #319eaa;}}
        QTabBar::tab {{padding:10px 18px;border-bottom:3px solid transparent;}}
        QTabBar::tab:selected {{font-weight:bold;border-bottom:3px solid #1b9387;}}
        QTabWidget::pane {{border:0;border-top:1px solid {line};}}
        QSplitter::handle {{background:{line};height:4px;}}
        """)

    def page(self, label):
        page = QWidget()
        self.tabs.addTab(page, label)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 12, 0, 6)
        return layout

    def audit_folder(self, field):
        path = QFileDialog.getExistingDirectory(self, "Choose folder", field.text())
        if path:
            field.setText(path)

    def open_audit(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.audit_path))):
            self.message("Open the saved HTML report in your browser.")

    def start_audit(self):
        if self.worker:
            return
        paths = [f.text().strip() for f in (self.audit_videos, self.audit_subtitles)]
        if not all(p and Path(p).is_dir() for p in paths):
            self.message("Choose both video and subtitle folders first.")
            return
        name = QFileDialog.getSaveFileName(
            self, "New audit report", "Season Audit.html", "HTML (*.html)"
        )[0]
        if not name:
            return
        target = Path(name)
        if not target.suffix:
            target = target.with_suffix(".html")
        if target.exists() or target.suffix.lower() != ".html":
            self.message("Choose a new HTML file. Existing reports are preserved.")
            return
        self.audit_open.setEnabled(False)
        self.audit_summary.setPlainText("Scanning. See Log for individual files.")
        settings = self.settings

        def task(stop, emit):
            report = scan(Path(paths[0]), Path(paths[1]), settings, stop, emit)
            save_report(report, target, stop)
            emit(
                Progress(
                    1,
                    1,
                    str(target),
                    "Report saved",
                    audit_summary=(
                        f"{len(report['files'])} videos compared with {len(report['episodes'])} subtitle entries\n\n"
                        + "Catalog coverage\n"
                        + "\n".join(f"{k}   {v}" for k, v in report["counts"].items())
                        + "\n\nVideo names\n"
                        + "\n".join(f"{k}   {v}" for k, v in report["names"].items())
                        + f"\n\n{target}"
                    ),
                )
            )
            return "Season Audit finished. Open report to inspect the results."

        self.start(task)
        self.worker.outcome.connect(self.audit_outcome)

    def audit_outcome(self, message):
        if message.startswith(("Error:", "Cancelled")):
            self.audit_summary.setPlainText(message)

    def pick(self, text, build, folder):
        control = button(text, lambda: self.choose(build, folder), folder)
        self.controls.append(control)
        return control

    def choose(self, build, folder):
        if folder:
            path = QFileDialog.getExistingDirectory(self, "Choose folder")
        else:
            mask = "Subtitles (*.srt *.vtt *.ass *.ssa)" if build else "All files (*)"
            path = QFileDialog.getOpenFileName(self, "Choose file", "", mask)[0]
        if path:
            self.batch("build" if build else "identify", Path(path))

    def message(self, text):
        self.status.setToolTip(text)
        self.status.setText(text[:110])
        self.log.appendPlainText(text)

    def refresh(self):
        self.entries = self.library.entries()
        self.summary.setText(
            "1 episode" if len(self.entries) == 1 else f"{len(self.entries)} episodes"
        )
        self.catalog.model().setRowCount(0)
        self.assignment.clear()
        self.assignment.addItem("Select a verified episode", None)
        for entry in self.entries:
            code = f"S{entry['season']:02d}E{entry['episode']:02d}"
            title = entry["title"]
            show = entry["show"] + (f" ({entry['year']})" if entry["year"] else "")
            append(
                self.catalog,
                [
                    show,
                    code,
                    title,
                    f"{entry['duration_s'] / 60:.1f}",
                    entry["variants"],
                    "Episode",
                    entry["postings"],
                ],
                entry,
            )
            self.assignment.addItem(f"{show} - {code} - {title}", entry)
        self.operations.model().setRowCount(0)
        for op in Journal(self.library).history():
            append(self.operations, [op["target"], op["mode"], op["state"], op["created"]], op)

    def preferences(self):
        editor = Preferences(self.root, self.settings, self)
        if editor.exec():
            self.settings = editor.settings
            self.apply_theme()
            self.message("Settings saved")

    def clear_results(self):
        self.results.clear()
        self.grid.model().setRowCount(0)
        self.details.clear()
        self.search.clear()
        self.status_filter.setCurrentIndex(0)
        self.count_statuses()
        self.export_button.setEnabled(False)
        self.mode.setCurrentIndex(0)

    def choose_library(self, create):
        dialog = QFileDialog.getSaveFileName if create else QFileDialog.getOpenFileName
        name = dialog(
            self,
            "Create library" if create else "Open library",
            str(self.root),
            "Library (*.sqlite3 *.sqlite *.db)",
        )[0]
        if name:
            self.switch_library(Path(name), create)

    def switch_library(self, path, create):
        try:
            if create:
                path.touch(exist_ok=False)
            elif not path.is_file():
                raise ValueError("Library not found")
            library = Library(path)
            settings = replace(self.settings, active_library=str(library.path))
            save(self.root, settings)
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.message(str(exc))
            return
        self.library, self.settings = library, settings
        self.location.setText(str(library.path))
        self.clear_results()
        self.refresh()
        self.message("Library opened")

    def edit_entry(self):
        rows = self.catalog.selectionModel().selectedRows()
        if len(rows) != 1:
            self.message("Select one episode to edit")
            return
        entry = rows[0].data(Qt.ItemDataRole.UserRole)
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit episode")
        form = QFormLayout(dialog)
        fields = {}
        for key, label in (
            ("show", "Show"),
            ("year", "Year (optional)"),
            ("season", "Season"),
            ("episode", "Episode"),
            ("title", "Title"),
            ("duration_s", "Duration in seconds"),
        ):
            value = entry[key]
            field = QLineEdit("" if value is None else str(value))
            fields[key] = field
            form.addRow(label, field)
        form.addRow(QLabel(f"Duration source: {entry['duration_source']}"))
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec():
            try:
                changes = {k: w.text() for k, w in fields.items()}
                changes["year"] = int(changes["year"] or 0)
                for key in ("season", "episode"):
                    changes[key] = int(changes[key])
                if changes["duration_s"] == str(entry["duration_s"]):
                    del changes["duration_s"]
                else:
                    changes["duration_s"] = float(changes["duration_s"])
                self.change_entries([entry], changes)
            except ValueError:
                self.message("Enter numbers for year, season, episode and duration")

    def remove_entries(self, whole_show):
        rows = [
            r.data(Qt.ItemDataRole.UserRole) for r in self.catalog.selectionModel().selectedRows()
        ]
        if not rows or (whole_show and len(rows) != 1):
            self.message("Select one row for a show, or one or more episodes to remove")
            return
        scope = "selected episodes"
        if whole_show:
            first = rows[0]
            rows = [
                e for e in self.entries if (e["show"], e["year"]) == (first["show"], first["year"])
            ]
            scope = f"all episodes of {first['show']}"
        if (
            QMessageBox.question(
                self,
                "Remove from library",
                f"Remove {scope} ({len(rows)} total) and their indexed cues?\nSource files will be kept.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.change_entries(rows, None)

    def change_entries(self, entries, edit):
        self.clear_results()

        def task(stop, emit):
            if stop.is_set():
                raise Cancelled()
            self.library.change(entries, edit=edit, confirmed=True)
            return f"Updated {len(entries)} library entries"

        self.start(task)

    def batch(self, command, path):
        if self.worker:
            return
        self.clear_results()
        engine = Engine(self.library, self.settings)
        show = self.show_title.text()
        overwrite = self.overwrite.isChecked()

        def task(stop, emit):
            count = errors = 0
            rows = []
            for event in engine.run(
                command, path, stop, show=show, overwrite=overwrite, progress=emit
            ):
                count += 1
                errors += event.detail.startswith("Error:")
                if event.result:
                    rows.append(event.result)
            if rows:
                emit(Progress(count, count, "", "Checking episode coverage and file copies"))
                batch = annotate_duplicates(rows, stop)
                emit(Progress(count, count, "", "Coverage checked", batch=tuple(batch)))
            return f"Processed {count}  |  Errors {errors}" if count else "No matching files"

        self.start(task)

    def start(self, task):
        if self.worker:
            return
        self.worker = Worker(task, self)
        for control in self.controls:
            control.setEnabled(False)
        self.cancel.setEnabled(True)
        self.progress.setRange(0, 0)
        self.progress.show()
        self.message("Working...")
        self.started = time.monotonic()
        self.worker.update.connect(self.update_job)
        self.worker.outcome.connect(self.message)
        self.worker.finished.connect(self.finish)
        self.worker.start()

    def stop(self):
        if self.worker:
            self.worker.stop.set()
            self.cancel.setEnabled(False)
            self.status.setText("Cancelling...")

    def finish(self):
        self.worker.deleteLater()
        self.worker = None
        self.cancel.setEnabled(False)
        self.progress.hide()
        for control in self.controls:
            control.setEnabled(True)
        self.export_button.setEnabled(bool(self.results))
        if self.results:
            results = {r.path: r for r in self.results}
            model = self.grid.model()
            cells = [model.item(i, 0) for i in range(model.rowCount())]
            for cell in cells:
                result = results[cell.data(Qt.ItemDataRole.UserRole).path]
                cell.setData(result, Qt.ItemDataRole.UserRole)
                state = model.item(cell.row(), 2)
                state.setText(
                    f"Part {result.part} of {result.parts}"
                    if result.finding == "Part"
                    else result.finding
                )
                state.setToolTip("\n".join([*coverage_lines(result), result.reason]))
            self.count_statuses()
            self.filter()
            self.inspect()
        self.refresh()
        if self.closing:
            self.close()

    def closeEvent(self, event):
        if self.worker:
            self.closing = True
            self.stop()
            event.ignore()
        else:
            event.accept()

    def update_job(self, event: Progress):
        if event.audit_summary:
            self.audit_path = Path(event.path)
            self.audit_summary.setPlainText(event.audit_summary)
            self.audit_open.setEnabled(True)
        self.progress.setRange(0, event.total)
        self.progress.setValue(event.completed)
        elapsed = time.monotonic() - self.started
        eta = elapsed * (event.total - event.completed) / max(1, event.completed)
        self.status.setText(
            f"{event.completed}/{event.total}   {elapsed:.1f}s elapsed   {eta:.0f}s remaining"
        )
        self.log.appendPlainText(f"{Path(event.path).name}   {event.detail}")
        if not event.total:
            self.status.setText(event.detail)
        if event.batch:
            self.results = list(event.batch)
        result = event.result
        if result:
            self.results.append(result)
            label = result.candidates[0].label if result.candidates else "No candidate"
            append(
                self.grid, [Path(result.path).name, label, result.finding, result.method], result
            )
            self.count_statuses()
            if self.search.text() or self.status_filter.currentIndex():
                self.filter()
            if len(self.results) == 1:
                self.grid.selectRow(0)

    def count_statuses(self):
        for i, name in enumerate(FINDINGS):
            count = len(self.results) if i == 0 else sum(r.finding == name for r in self.results)
            self.status_filter.setItemText(i, f"{name} ({count})")

    def filter(self):
        needle = self.search.text().casefold()
        model = self.grid.model()
        status = FINDINGS[self.status_filter.currentIndex()]
        for i in range(model.rowCount()):
            self.grid.setRowHidden(
                i,
                (
                    status != "All"
                    and model.item(i, 0).data(Qt.ItemDataRole.UserRole).finding != status
                )
                or not any(needle in model.item(i, j).text().casefold() for j in (0, 1)),
            )
        if self.grid.currentIndex().isValid() and self.grid.isRowHidden(
            self.grid.currentIndex().row()
        ):
            self.grid.setCurrentIndex(model.index(-1, -1))

    def inspect(self):
        result = selected(self.grid)
        self.assignment.setCurrentIndex(0)
        if not result:
            self.details.clear()
            return
        lines = coverage_lines(result)
        if result.candidates:
            lines.extend(
                [
                    f"Proposed name: {proposed_name(result)}",
                    f"Reference subtitle: {result.candidates[0].reference_file}",
                ]
            )
        lines += [
            result.reason,
            f"{result.path}   {result.backend}   {result.elapsed_s:.2f}s",
            f"Raw margin: {result.margin if result.margin is not None else 'unavailable'}",
            *result.sources,
        ]
        for candidate in result.candidates:
            lines.append(
                f"\n{candidate.label}   Raw score {candidate.score:.3f}   "
                f"{candidate.regions} regions   Offset {candidate.offset_s:+.1f}s"
            )
            for q, r, query, ref in candidate.samples[:2]:
                lines.extend(
                    [f"Query {q / 1000:.1f}s   {query}", f"Reference {r / 1000:.1f}s   {ref}"]
                )
        self.details.setPlainText("\n".join(lines))

    def use_match(self):
        result = selected(self.grid)
        self.assignment.setCurrentIndex(0)
        if not result or not result.candidates:
            self.message("Select a video with a subtitle match.")
            return
        if result.finding != "Matched":
            self.message("Check the evidence and select an episode manually for this result.")
            return
        lead = result.candidates[0]
        for i in range(1, self.assignment.count()):
            entry = self.assignment.itemData(i)
            if entry["id"] == lead.episode_id and entry["revision"] == result.generation:
                self.assignment.setCurrentIndex(i)
                self.message("Subtitle title selected. Check Preview before confirming.")
                return
        self.message("Library changed. Identify this video again.")

    def export_results(self):
        path, kind = QFileDialog.getSaveFileName(
            self, "Export results", "episodes", "JSON (*.json);;CSV (*.csv)"
        )
        if path:
            try:
                rows = [export(r) for r in self.results]
                csv = kind.startswith("CSV")
                if not Path(path).suffix:
                    path += ".csv" if csv else ".json"
                with Path(path).open("x", encoding="utf-8", newline="") as stream:
                    if csv:
                        write_csv(stream, rows)
                    else:
                        json.dump(rows, stream, indent=2)
                self.message("Export complete")
            except OSError as exc:
                self.message(str(exc))

    def rebuild(self):
        def task(stop, emit):
            self.library.rebuild(stop)
            return "Reference index rebuilt"

        self.start(task)

    def preview(self):
        result = selected(self.grid)
        entry = self.assignment.currentData()
        if not result or not entry or self.grid.isRowHidden(self.grid.currentIndex().row()):
            self.message("Select a file and manually verify an episode before preview.")
            return
        mode = self.mode.currentText().lower()
        dest = QFileDialog.getExistingDirectory(self, "Destination") if mode != "rename" else "."
        if not dest:
            return
        try:
            if (
                result.part
                and entry["id"] == result.candidates[0].episode_id
                and entry["revision"] == result.generation
            ):
                entry = {**entry, "title": part_title(entry["title"], result.part)}
            plan = preview(Path(result.path), Path(dest), entry, mode)
        except (OSError, ValueError) as exc:
            self.message(str(exc))
            return
        if (
            QMessageBox.question(
                self,
                "Confirm manual assignment",
                f"{mode.title()} this file?\n\n{plan.source}\n\nTo\n{plan.target}",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return

        def task(stop, emit):
            Journal(self.library).execute(plan, stop, confirmed=True)
            return "Operation complete. See History for undo."

        self.start(task)

    def reconcile(self):
        def task(stop, emit):
            states = Journal(self.library).reconcile(stop)
            return f"Checked {len(states)} interrupted operations. Inspect manually: {list(states.values()).count('inspect')}"

        self.start(task)

    def undo(self):
        op = selected(self.operations)
        if not op or op["state"] != "completed":
            self.message("Select a completed operation")
            return
        action = "Remove the verified copy" if op["mode"] == "copy" else "Restore the original path"
        if (
            QMessageBox.question(
                self,
                "Confirm undo",
                f"{action}?\n\n{op['target']}\n\nOriginal\n{op['source']}",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            != QMessageBox.StandardButton.Yes
        ):
            return

        def task(stop, emit):
            Journal(self.library).undo(op["id"], stop, confirmed=True)
            return "Undo complete"

        self.start(task)


def launch(root=None, library=None):
    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("EpisodeSleuth 2")
    try:
        root = root or state_path()
        if library is None:
            try:
                library = Library(library_path(root, load(root)[0]))
            except (ValueError, OSError, sqlite3.Error) as error:
                window = Window(root, Library(root / "library.sqlite3"))
                window.message(f"Using default library. {error}")
            else:
                window = Window(root, library)
        else:
            window = Window(root, library)
    except (OSError, ValueError, sqlite3.Error) as exc:
        QMessageBox.critical(None, "EpisodeSleuth 2", str(exc))
        return 2
    window.show()
    return app.exec()
