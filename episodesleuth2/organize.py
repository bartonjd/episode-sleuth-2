"""Confirmed file operations with exclusive publication and a durable per-library journal."""

import hashlib
import os
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path
from threading import Event

from .library import Library
from .model import Cancelled, Result, checkpoint

JOURNAL = """CREATE TABLE IF NOT EXISTS operations(
 id TEXT PRIMARY KEY,batch TEXT NOT NULL,source TEXT NOT NULL,target TEXT NOT NULL,
 mode TEXT NOT NULL,state TEXT NOT NULL,source_identity TEXT NOT NULL,
 target_identity TEXT,digest TEXT,error TEXT,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"""


def component(value: str) -> str:
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip().strip(".")[:120].rstrip(". ")
    if re.fullmatch(r"(?i)(con|aux|nul|prn|com[1-9]|lpt[1-9])(?:\..*)?", value):
        value = "_" + value
    return value or "Untitled"


def identity(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected an ordinary file")
    s = path.stat()
    return f"{s.st_dev}/{s.st_ino}/{s.st_size}/{s.st_mtime_ns}"


def checksum(path: Path, stop: Event) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            checkpoint(stop)
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class Plan:
    source: Path
    target: Path
    mode: str
    source_identity: str


def episode_filename(show, season, episode, title, suffix):
    code = f"S{season:02d}E{episode:02d}"
    prefix = f"{component(show)[:85]} - {code}"
    return prefix + (f" - {component(title)}" if title else "") + suffix


def part_title(title, part):
    if not part:
        return title
    return (title[:100] + " - " if title else "") + f"Part {part}"


def proposed_name(result: Result) -> str:
    if not result.candidates:
        return ""
    lead = result.candidates[0]
    return episode_filename(
        lead.show,
        lead.season,
        lead.episode,
        part_title(lead.title, result.part),
        Path(result.path).suffix,
    )


def preview(source: Path, destination: Path, entry: dict, mode: str = "copy") -> Plan:
    if mode not in ("copy", "move", "rename"):
        raise ValueError("Unknown operation")
    # Normalize Windows short names and parent aliases at preview time. Keep
    # the final component unresolved so identity() can still reject symlinks.
    source = source.parent.resolve(strict=True) / source.name
    fingerprint = identity(source)
    show = component(entry["show"] + (f" ({entry['year']})" if entry.get("year") else ""))
    folder = (
        source.parent
        if mode == "rename"
        else destination.resolve() / show / f"Season {entry['season']:02d}"
    )
    target = folder / episode_filename(
        show, entry["season"], entry["episode"], entry["title"], source.suffix
    )
    if mode != "rename" and not target.resolve().is_relative_to(destination.resolve()):
        raise ValueError("Destination escapes the chosen directory")
    if os.path.lexists(target):
        raise FileExistsError(f"Destination exists: {target}")
    parent = next((p for p in target.parents if p.exists()), None)
    if not parent or not parent.is_dir() or not os.access(parent, os.W_OK):
        raise PermissionError("Destination folder is unavailable or read-only")
    if shutil.disk_usage(parent).free < source.stat().st_size:
        raise OSError("Insufficient space for a verified copy")
    return Plan(source, target, mode, fingerprint)


class Journal:
    def __init__(self, library: Library):
        self.library = library
        with library.connection(write=True) as db:
            db.execute(JOURNAL)

    def history(self):
        with self.library.connection(snapshot=True) as db:
            return [dict(r) for r in db.execute("SELECT * FROM operations ORDER BY rowid DESC")]

    def _state(self, key, state, *, error=None, digest=None, target_id=None):
        with self.library.connection(write=True) as db:
            db.execute(
                """UPDATE operations SET state=?,error=?,digest=coalesce(?,digest),
                        target_identity=coalesce(?,target_identity) WHERE id=?""",
                (state, error, digest, target_id, key),
            )

    def execute(
        self, plan: Plan, stop: Event, *, confirmed: bool = False, batch: str | None = None
    ):
        if not confirmed:
            raise ValueError("Explicit confirmation required")
        src, dst = plan.source, plan.target
        key = uuid.uuid4().hex
        with self.library.connection(write=True) as db:
            db.execute(
                """INSERT INTO operations(id,batch,source,target,mode,state,source_identity)
                        VALUES(?,?,?,?,?,'planned',?)""",
                (key, batch or key, str(src), str(dst), plan.mode, plan.source_identity),
            )
        published = False
        try:
            checkpoint(stop)
            if plan.mode not in ("copy", "move", "rename") or identity(src) != plan.source_identity:
                raise ValueError("Source or mode changed. Preview again.")
            if os.path.lexists(dst):
                raise FileExistsError("Destination exists")
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.parent.resolve() != dst.parent:
                raise ValueError("Destination includes a redirected directory")
            digest = self._publish(src, dst, stop, plan.source_identity)
            published = True
            target_id = identity(dst)
            self._state(key, "published", digest=digest, target_id=target_id)
            if plan.mode == "copy" and (
                checksum(dst, stop) != digest or identity(dst) != target_id
            ):
                raise ValueError("Destination changed after publication. Inspect both files.")
            if plan.mode != "copy":
                checkpoint(stop)
                if identity(src) != plan.source_identity or checksum(src, stop) != digest:
                    raise ValueError("Source changed. Both files retained.")
                if (
                    checksum(dst, stop) != digest
                    or identity(dst) != target_id
                    or identity(src) != plan.source_identity
                ):
                    raise ValueError("Files changed during verification. Original retained.")
                src.unlink()
            self._state(key, "completed")
            return key
        except (OSError, ValueError, Cancelled) as exc:
            self._state(key, "inspect" if published else "failed", error=str(exc))
            raise

    @staticmethod
    def _publish(src: Path, dst: Path, stop: Event, expected: str) -> str:
        temp = tempfile.NamedTemporaryFile(dir=dst.parent, delete=False, prefix=".es2-")
        staged = Path(temp.name)
        try:
            digest = hashlib.sha256()
            with temp, src.open("rb") as inp:
                while chunk := inp.read(1024 * 1024):
                    checkpoint(stop)
                    digest.update(chunk)
                    temp.write(chunk)
                temp.flush()
                os.fsync(temp.fileno())
            if checksum(staged, stop) != digest.hexdigest() or identity(src) != expected:
                raise ValueError("Copy verification failed")
            checkpoint(stop)
            # Windows rename and POSIX hard-link publication both reject occupied targets.
            if os.name == "nt":
                os.rename(staged, dst)
            else:
                os.link(staged, dst)
            return digest.hexdigest()
        finally:
            staged.unlink(missing_ok=True)

    def reconcile(self, stop: Event):
        """Resolve provable journal outcomes without mutating any media."""
        outcomes = {}
        for row in self.history():
            checkpoint(stop)
            state = row["state"]
            if state not in {"published", "inspect", "planned", "reversing"}:
                continue
            src, dst = Path(row["source"]), Path(row["target"])
            result = "inspect"
            digest = row["digest"]
            try:
                if not os.path.lexists(dst):
                    if (
                        state == "reversing"
                        and digest
                        and identity(src)
                        and checksum(src, stop) == digest
                    ):
                        result = "reverted"
                    elif state == "planned" and identity(src) == row["source_identity"]:
                        result = "failed"
                elif (
                    digest
                    and identity(dst) == row["target_identity"]
                    and checksum(dst, stop) == digest
                ):
                    if row["mode"] == "copy":
                        if (
                            identity(src) == row["source_identity"]
                            and checksum(src, stop) == digest
                        ):
                            result = "completed"
                    elif not os.path.lexists(src):
                        result = "completed"
            except (OSError, ValueError):
                result = "inspect"
            note = {
                "inspect": "Check both paths manually. No files changed by reconciliation.",
                "failed": "No destination found. Re-preview before retrying.",
            }.get(result)
            with self.library.connection(write=True) as db:
                changed = db.execute(
                    "UPDATE operations SET state=?,error=? WHERE id=? AND state=?",
                    (result, note, row["id"], state),
                )
                if changed.rowcount:
                    outcomes[row["id"]] = result
        return outcomes

    def undo(self, key: str, stop: Event, *, confirmed: bool = False):
        if not confirmed:
            raise ValueError("Confirm the reversal after inspecting history")
        with self.library.connection(write=True) as db:
            row = db.execute(
                "SELECT * FROM operations WHERE id=? AND state='completed'", (key,)
            ).fetchone()
            if not row:
                raise ValueError("This operation is unavailable for undo")
            db.execute("UPDATE operations SET state='reversing' WHERE id=?", (key,))
        src, dst = Path(row["source"]), Path(row["target"])
        restored = False
        try:
            if identity(dst) != row["target_identity"] or checksum(dst, stop) != row["digest"]:
                raise ValueError("Destination changed. Undo refused.")
            if row["mode"] == "copy":
                if identity(src) != row["source_identity"] or checksum(src, stop) != row["digest"]:
                    raise ValueError("Original changed or missing. Copy retained.")
            else:
                if os.path.lexists(src):
                    raise FileExistsError("Original path is now occupied")
                self._publish(dst, src, stop, row["target_identity"])
                restored = True
            checkpoint(stop)
            if checksum(src, stop) != row["digest"] or identity(dst) != row["target_identity"]:
                raise ValueError("Files changed during undo")
            dst.unlink()
            self._state(key, "reverted")
        except (OSError, ValueError, Cancelled) as exc:
            self._state(key, "inspect" if restored else "completed", error=str(exc))
            raise
