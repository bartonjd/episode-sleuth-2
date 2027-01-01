"""Local CLI. Standard output carries results and diagnostics go to standard error."""

import argparse
import csv
import hashlib
import json
import sqlite3
import sys
from dataclasses import asdict
from pathlib import Path
from threading import Event

from .audit import scan
from .audit_report import save_report
from .coverage import annotate_duplicates
from .engine import Engine
from .library import Library
from .model import Cancelled
from .organize import Journal, preview, proposed_name
from .settings import LANGUAGES, Settings, library_path, load, save, state_path


def parser():
    p = argparse.ArgumentParser(
        prog="episodesleuth2", description="Build a local episode library and inspect evidence."
    )
    p.add_argument("--config-dir", type=Path)
    p.add_argument("--library", type=Path)
    commands = p.add_subparsers(dest="command")
    commands.add_parser("gui", help="Open the desktop application")
    commands.add_parser("list", help="List canonical library entries")
    audit = commands.add_parser(
        "audit", help="Compare all videos recursively with one trusted subtitle catalog"
    )
    audit.add_argument("videos", type=Path)
    audit.add_argument("subtitles", type=Path)
    audit.add_argument("report", type=Path, help="New HTML or JSON file")
    edit = commands.add_parser("edit", help="Preview changes to one library entry")
    edit.add_argument("episode_id", type=int)
    for name in ("show", "title", "year", "season", "episode", "duration-s"):
        edit.add_argument("--" + name, type=str if name in ("show", "title") else int)
    edit.add_argument("--confirm")
    remove = commands.add_parser("remove", help="Preview removal from the library only")
    remove.add_argument("episode_ids", type=int, nargs="+")
    remove.add_argument("--confirm")
    commands.add_parser("rebuild", help="Regenerate the index from stored cues")
    commands.add_parser("history", help="Inspect the operation journal")
    commands.add_parser("reconcile", help="Recheck interrupted operations without changing media")
    legacy = commands.add_parser("import-v1", help="Read a consistent v1 database snapshot once")
    legacy.add_argument("snapshot", type=Path)
    legacy.add_argument("trusted_folder", type=Path)
    for name in ("build", "identify", "settings"):
        cmd = commands.add_parser(name)
        if name != "settings":
            cmd.add_argument("path", type=Path)
        cmd.add_argument("--language", choices=LANGUAGES)
        cmd.add_argument("--workers", type=int)
        if name == "build":
            cmd.add_argument("--show", default="")
            cmd.add_argument("--overwrite", action="store_true")
        else:
            cmd.add_argument("--depth", type=int)
            cmd.add_argument("--extensions")
            cmd.add_argument("--backend", choices=("auto", "cpu", "vulkan0", "vulkan1"))
            for key in ("whisper-exe", "whisper-model", "ocr-exe", "ocr-data"):
                cmd.add_argument("--" + key)
        if name == "settings":
            cmd.add_argument("--theme", choices=("auto", "light", "dark"))
        if name == "identify":
            cmd.add_argument("--format", choices=("json", "csv"), default="json")
            cmd.add_argument(
                "--evidence", action="store_true", help="Include local dialogue in JSON output"
            )
    plan = commands.add_parser("organize", help="Preview a manually selected library assignment")
    plan.add_argument("path", type=Path)
    plan.add_argument("episode_id", type=int)
    plan.add_argument("destination", type=Path)
    plan.add_argument("--mode", choices=("copy", "move", "rename"), default="copy")
    plan.add_argument("--confirm", help="Token returned by the exact preview")
    reverse = commands.add_parser("undo")
    reverse.add_argument("id")
    reverse.add_argument("--confirm", help="Token returned by the reversal preview")
    return p


def export(result, include_evidence=False):
    data = asdict(result)
    data["finding"] = result.finding
    data["proposed_name"] = proposed_name(result)
    if not include_evidence:
        for candidate in data["candidates"]:
            candidate.pop("samples")
    return data


def _confirmation(payload, token):
    value = json.dumps(payload, default=str, sort_keys=True)
    digest = hashlib.sha256(value.encode()).hexdigest()[:16]
    if not token:
        print(json.dumps(dict(preview=payload, confirm=digest), default=str))
        return False
    if token != digest:
        raise ValueError("Preview changed. Inspect the latest preview before confirming.")
    return True


def run(args):
    root = state_path(args.config_dir)
    settings, warning = load(root)
    if warning:
        print(warning, file=sys.stderr)
    updates = {k: v for k, v in vars(args).items() if k in asdict(settings) and v is not None}
    settings = Settings.parse({**asdict(settings), **updates})
    if args.command == "settings":
        if updates:
            save(root, settings)
        print(json.dumps(asdict(settings)))
        return 0
    if args.command in (None, "gui"):
        from .desktop import launch

        return launch(root, Library(args.library) if args.library else None)
    if args.command == "audit":
        if args.report.exists() or args.report.suffix.lower() not in {".html", ".json"}:
            raise ValueError("Choose a new HTML or JSON file")
        stop = Event()
        report = scan(args.videos, args.subtitles, settings, stop)
        save_report(report, args.report, stop)
        print(
            json.dumps(
                {
                    "videos": len(report["files"]),
                    "episodes": report["counts"],
                    "names": report["names"],
                }
            )
        )
        return 0
    library = Library(args.library or library_path(root, settings))
    engine = Engine(library, settings)
    stop = Event()
    if args.command == "reconcile":
        print(json.dumps(Journal(library).reconcile(stop)))
        return 0
    if args.command in ("edit", "remove"):
        ids = {args.episode_id} if args.command == "edit" else set(args.episode_ids)
        selected = [e for e in library.entries() if e["id"] in ids]
        if len(selected) != len(ids):
            raise ValueError("Check episode IDs with list")
        edit = None
        if args.command == "edit":
            edit = {
                k: v
                for k, v in vars(args).items()
                if k in ("show", "title", "year", "season", "episode", "duration_s")
                and v is not None
            }
            if not edit:
                raise ValueError("Provide at least one field to edit")
        if _confirmation(
            dict(library=library.path, action=args.command, entries=selected, changes=edit),
            args.confirm,
        ):
            library.change(selected, edit=edit, confirmed=True)
            print(json.dumps({"updated": len(selected)}))
        return 0
    if args.command == "import-v1":
        print(json.dumps(library.import_legacy(args.snapshot, args.trusted_folder, stop)))
        return 0
    if args.command == "rebuild":
        library.rebuild(stop)
        print(json.dumps({"rebuild": "complete"}))
        return 0
    if args.command in ("history", "list"):
        rows = library.entries() if args.command == "list" else Journal(library).history()
        print(json.dumps(rows))
        return 0 if rows else 1
    if args.command == "organize":
        entry = next((e for e in library.entries() if e["id"] == args.episode_id), None)
        if not entry:
            raise ValueError("Select an existing episode ID from list")
        plan = preview(args.path, args.destination, entry, args.mode)
        if _confirmation(asdict(plan), args.confirm):
            print(json.dumps(dict(operation=Journal(library).execute(plan, stop, confirmed=True))))
        return 0
    if args.command == "undo":
        journal = Journal(library)
        row = next(
            (r for r in journal.history() if r["id"] == args.id and r["state"] == "completed"), None
        )
        if not row:
            raise ValueError("Select a completed operation from history")
        if _confirmation(row, args.confirm):
            journal.undo(args.id, stop, confirmed=True)
            print(json.dumps({"reverted": args.id}))
        return 0
    rows = []
    try:
        for event in engine.run(
            args.command,
            args.path,
            stop,
            show=getattr(args, "show", ""),
            overwrite=getattr(args, "overwrite", False),
        ):
            if event.result:
                rows.append(event.result)
            else:
                rows.append(asdict(event))
    except KeyboardInterrupt:
        stop.set()
        raise
    if args.command == "identify":
        rows = [export(r, args.evidence) for r in annotate_duplicates(rows, stop)]
    if getattr(args, "format", None) == "csv" and rows:
        write_csv(sys.stdout, rows)
    else:
        print(json.dumps(rows))
    if not rows:
        print("No matching files. Check the folder, extensions and scan depth.", file=sys.stderr)
        return 1
    if all(row.get("reason", row.get("detail", "")).startswith("Error:") for row in rows):
        print("No files could be processed. Check source access and media tools.", file=sys.stderr)
        return 2
    return 0


def write_csv(stream, rows):
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                **row,
                "candidates": json.dumps(row["candidates"]),
                "sources": json.dumps(row["sources"]),
                "exact_peers": json.dumps(row["exact_peers"]),
            }
        )


def main(argv=None):
    try:
        return run(parser().parse_args(argv))
    except (OSError, ValueError, sqlite3.Error, ImportError, RuntimeError) as exc:
        print(f"EpisodeSleuth 2: {exc}", file=sys.stderr)
        return 2
    except (Cancelled, KeyboardInterrupt):
        return 130
