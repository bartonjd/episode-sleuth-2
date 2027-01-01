"""Streaming application commands shared by the CLI and desktop."""

import hashlib
import json
import os
import sqlite3
import time
from collections.abc import Callable, Iterator
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import asdict, replace
from pathlib import Path
from threading import Event, Lock

from . import media
from .coverage import measure
from .library import Library
from .matching import rank, reason
from .model import Match, Progress, Result, checkpoint
from .passages import retry_times
from .settings import Settings
from .subtitles import TEXT_SUFFIXES, reference

ERRORS = (OSError, ValueError, RuntimeError, sqlite3.Error, OverflowError)
POLICY = "word-time-review-9"


def needs_more(outcomes):
    if not any(r and not t.method.startswith("Sidecar") for t, r in outcomes):
        return True
    winners = {r[0].episode_id for _, r in outcomes if r}
    return len(winners) != 1 or any(
        len(r) > 1 and r[0].score - r[1].score < 0.10 for _, r in outcomes
    )


def discover(root: Path, extensions: tuple[str, ...], depth: int, stop: Event) -> list[Path]:
    root = root.resolve(strict=True)
    if root.is_file():
        if root.suffix.lower().lstrip(".") not in extensions:
            raise ValueError("File type is outside the configured extension list")
        return [root]
    paths = []

    def fail(exc):
        raise exc

    for directory, subfolders, files in root.walk(on_error=fail):
        checkpoint(stop)
        if depth >= 0 and len(directory.relative_to(root).parts) >= depth:
            subfolders.clear()
        for filename in files:
            path = directory / filename
            if path.suffix.lower().lstrip(".") in extensions and not path.is_symlink():
                paths.append(path)
    return sorted(paths)


class Engine:
    def __init__(self, library: Library, settings: Settings):
        self.library = library
        self.settings = settings
        self.speech_lock = Lock()

    def _identify(self, path: Path, stop: Event, audit=False) -> Result:
        pending = []
        options = {"neighbors": False} if audit else {}
        duration, tracks, warnings = media.extract(
            path, self.settings, stop, pending=pending, **options
        )
        # Re-probe and key on the exact extracted content, including stream method and language.
        # Failed acquisition and speech fallback are intentionally retried on the next run.
        key = None
        if len(tracks) == 1 and not warnings and not pending:
            payload = json.dumps([duration, *[asdict(t) for t in tracks]], ensure_ascii=False)
            key = hashlib.sha256(payload.encode()).hexdigest()
        with self.library.connection(snapshot=True) as db:
            revision = db.execute("SELECT revision FROM generation").fetchone()[0]
            if not db.execute("SELECT 1 FROM variants LIMIT 1").fetchone():
                return Result(
                    str(path), "Review", "Build a reference library first", duration_s=duration
                )
            if key:
                cached = db.execute(
                    """SELECT result FROM decisions WHERE evidence_key=?
                                  AND revision=? AND policy=?""",
                    (key, revision, POLICY),
                ).fetchone()
                if cached:
                    doc = json.loads(cached[0])
                    doc["exact_peers"] = ()
                    doc["sources"] = tuple(doc["sources"])
                    doc["candidates"] = tuple(
                        Match(**{**c, "samples": tuple(map(tuple, c["samples"]))})
                        for c in doc["candidates"]
                    )
                    return Result(
                        **{**doc, "path": str(path), "duration_s": duration, "cached": True}
                    )
            outcomes = [(track, rank(db, track, stop)) for track in tracks if track.cues]
            if pending and needs_more(outcomes):
                for bitmap in media.recognize(pending, self.settings, stop, warnings, query=path):
                    outcomes.append((bitmap, rank(db, bitmap, stop)))
            if (
                duration
                and path.suffix.lower() not in media.BITMAP_FILES + (".sub",)
                and needs_more(outcomes)
            ):
                if self.settings.whisper_exe:
                    try:
                        with self.speech_lock:
                            checkpoint(stop)
                            audio = media.speech(path, duration, self.settings, stop)
                        first = rank(db, audio, stop)
                        outcomes.append((audio, first))
                        # Five more independent windows only if the first speech
                        # pass is inconclusive. Leave enough room for a full
                        # clip after the last original 90% sample.
                        if duration >= 245 and (
                            not first or first[0].approximate or needs_more([(audio, first)])
                        ):
                            with self.speech_lock:
                                checkpoint(stop)
                                more = media.speech(
                                    path,
                                    duration,
                                    self.settings,
                                    stop,
                                    retry=True,
                                    windows=retry_times(db, first, duration),
                                )
                            second = rank(db, more, stop)
                            outcomes.append((more, second))
                            if not first and not second:
                                combined = replace(
                                    audio,
                                    method="Speech combined",
                                    cues=tuple(
                                        sorted(audio.cues + more.cues, key=lambda c: c.start)
                                    ),
                                    backend=audio.backend
                                    if audio.backend == more.backend
                                    else f"{audio.backend}, {more.backend}",
                                )
                                together = rank(db, combined, stop)
                                if together:
                                    outcomes.append((combined, together))
                    except ERRORS as exc:
                        warnings.append(str(exc))
                elif not any(r for _, r in outcomes):
                    warnings.append("Configure a local speech model in Settings")
            if not outcomes:
                return Result(
                    str(path),
                    "Review",
                    " / ".join(warnings) or "No usable dialogue",
                    duration_s=duration,
                    generation=revision,
                )
            # Standalone sidecars may have been named incorrectly. Preserve the
            # media-derived lead when a neighboring file points elsewhere.
            track, ranked = max(
                outcomes,
                key=lambda pair: (
                    bool(pair[1]),
                    not pair[0].method.startswith("Sidecar"),
                    bool(pair[1]) and not pair[1][0].approximate,
                    pair[1][0].score if pair[1] else 0,
                ),
            )
            conflict = len({r[0].episode_id for _, r in outcomes if r}) > 1
            margin = round(ranked[0].score - ranked[1].score, 6) if len(ranked) > 1 else None
            notes = [reason(ranked, conflict), *warnings]
            if track.method.startswith("Sidecar"):
                notes.append("Check that the sidecar belongs to this video")
            if ranked and ranked[0].approximate:
                notes.append("Approximate wording aligned across multiple regions")
            sources = tuple(
                f"{t.method} ({t.language}, {t.backend}) - "
                + ("Approximate wording, " if r and r[0].approximate else "")
                + (f"{r[0].label}, {r[0].regions} regions" if r else "no timed candidate")
                for t, r in outcomes
            )
            result = Result(
                str(path),
                "Review",
                " / ".join(notes),
                track.method,
                duration,
                candidates=ranked,
                margin=margin,
                backend=track.backend,
                generation=revision,
                sources=sources,
                conflict=conflict,
                **(measure(db, track, ranked[0], duration, stop) if ranked else {}),
            )
        if (
            key
            and ranked
            and not warnings
            and len(outcomes) == 1
            and not needs_more(outcomes)
            and not track.method.startswith("Speech")
        ):
            document = asdict(result)
            document["path"] = ""
            with self.library.connection(write=True) as db:
                db.execute(
                    """INSERT OR REPLACE INTO decisions(evidence_key,revision,policy,result)
                           SELECT ?,?,?,? WHERE (SELECT revision FROM generation)=?""",
                    (key, revision, POLICY, json.dumps(document), revision),
                )
        return result

    def run(
        self,
        command: str,
        root: Path,
        stop: Event,
        *,
        show="",
        overwrite=False,
        progress: Callable[[Progress], None] | None = None,
    ) -> Iterator[Progress]:
        if command not in {"build", "identify", "audit"}:
            raise ValueError("Unknown batch command")
        build = command == "build"
        exts = tuple(s[1:] for s in TEXT_SUFFIXES) if build else self.settings.extensions
        if not build and root.is_file():
            exts = (*exts, *(s[1:] for s in TEXT_SUFFIXES), "sup", "idx", "sub", "mks")
        paths = discover(
            root, exts, -1 if build or command == "audit" else self.settings.depth, stop
        )
        total = len(paths)
        if progress:
            progress(Progress(0, total, "", "Reading references" if build else "Analyzing files"))
        workers = self.settings.workers or min(4, os.cpu_count() or 1)
        completed = 0
        remaining = iter(paths)
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="episodesleuth") as pool:
            jobs = {}

            def submit():
                path = next(remaining, None)
                if path is None:
                    return
                if build:
                    job = pool.submit(reference, path, self.settings, show)
                elif command == "audit":
                    job = pool.submit(self._identify, path, stop, True)
                else:
                    job = pool.submit(self._identify, path, stop)
                jobs[job] = (path, time.monotonic())

            try:
                for _ in range(min(workers, total)):
                    submit()
                while jobs:
                    checkpoint(stop)
                    done, _ = wait(jobs, return_when=FIRST_COMPLETED, timeout=0.2)
                    for future in done:
                        checkpoint(stop)
                        path, start = jobs.pop(future)
                        completed += 1
                        result = None
                        try:
                            value = future.result()
                            if build:
                                detail = self.library.ingest(value, overwrite)
                            else:
                                result = replace(value, elapsed_s=time.monotonic() - start)
                                detail = result.reason
                        except ERRORS as exc:
                            detail = f"Error: {exc}"
                            if not build:
                                result = Result(
                                    str(path), "Review", detail, elapsed_s=time.monotonic() - start
                                )
                        event = Progress(completed, total, str(path), detail, result)
                        if progress:
                            progress(event)
                        yield event
                        submit()
            finally:
                if jobs:
                    stop.set()
                for job in jobs:
                    job.cancel()
