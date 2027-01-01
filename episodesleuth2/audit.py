"""Read-only season inventory. Interpret video names only after matching."""

import re
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from . import media
from .coverage import annotate_duplicates, measure
from .engine import ERRORS, Engine, discover
from .library import Library
from .matching import rank
from .model import Progress, checkpoint
from .organize import proposed_name
from .subtitles import NUMBER, TEXT_SUFFIXES, parse_cues, words

UNRESOLVED = {"No match", "Error", "Conflict", "Close call", "Sidecar only"}


def normalize(value):
    return re.sub(r"[\W_]+", "", value.casefold())


def name_check(row):
    """Report all differences without changing scores, order or identity."""
    path = Path(row.path)
    target = Path(proposed_name(row))
    if path.name.casefold() == target.name.casefold():
        return "Matches"
    found = list(NUMBER.finditer(path.stem))
    if len(found) != 1:
        return "Check name"
    hit = found[0]
    lead = row.candidates[0]
    season = hit[1] or hit[3]
    episode = hit[2] or hit[4] or hit[5]
    tail = path.stem[hit.end() :]
    multi = re.match(r"^(?:e\d+|[ ._-]*[-+&][ ._-]*(?:e?\d+|s\d+e\d+))", tail, re.I)
    wrong_number = not season or (int(season), int(episode)) != (lead.season, lead.episode) or multi
    title = tail[multi.end() :] if multi else tail
    expected = lead.title + (f" Part {row.part}" if row.part else "")
    wrong_title = normalize(title) != normalize(expected)
    if wrong_number and wrong_title:
        return "Number and title"
    if wrong_number:
        return "Number"
    if wrong_title:
        return "Title"
    if normalize(path.stem[: hit.start()]) != normalize(lead.show):
        return "Series or year"
    return "Formatting"


def flagged_names(folder):
    """Honor explicit uncertainty flags from plain-text subtitle catalog notes."""
    names = set()
    for path in folder.glob("*.txt"):
        if path.is_symlink() or path.stat().st_size > 2_000_000:
            continue
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            if line.strip().casefold().startswith("[uncertain]"):
                names.add(line.strip()[11:].strip().casefold())
    return names


def quality(row):
    if (
        row.conflict
        or (row.margin is not None and row.margin < 0.10)
        or row.finding in UNRESOLVED
        or not row.candidates
        or row.method.startswith("Sidecar")
    ):
        return "Unidentified"
    lead = row.candidates[0]
    if not row.duration_s or not row.reference_s or row.end_s <= row.start_s:
        return "Review"
    if row.end_s - row.start_s < 0.80 * row.duration_s * lead.rate:
        return "Possible extra content"
    if lead.approximate or lead.regions < 3 or lead.anchor_span_s < 0.35 * row.duration_s:
        if row.caption_checks < 3 and not row.rechecked:
            return "Review"
    if row.relationship in {"Shared title", "Overlap"}:
        return "Review"
    if row.part:
        return "Part"
    if row.end_s - row.start_s < 0.90 * row.reference_s:
        return "Partial"
    return "Full"


def recheck(engine, row, stop):
    """Use disjoint clips for weak speech matches. Require agreement in identity and time."""
    if (
        not engine.settings.whisper_exe
        or not row.duration_s
        or row.duration_s < 600
        or row.conflict
        or not row.method.startswith("Speech")
        or (row.candidates and quality(row) != "Review")
    ):
        return row
    try:
        track = media.speech(
            Path(row.path),
            row.duration_s,
            engine.settings,
            stop,
            retry=True,
            windows=[row.duration_s * x for x in (0.04, 0.23, 0.44, 0.64, 0.84)],
        )
        with engine.library.connection(snapshot=True) as db:
            matches = rank(db, track, stop)
            if not matches or (len(matches) > 1 and matches[0].score - matches[1].score < 0.1):
                return row
            lead = matches[0]
            if row.candidates:
                prior = row.candidates[0]
                if prior.episode_id != lead.episode_id:
                    return replace(
                        row, conflict=True, reason="Independent clips favor " + lead.label
                    )
                if (
                    lead.variant != prior.variant
                    or lead.approximate
                    or max(
                        abs(lead.offset_s - prior.offset_s + t * (lead.rate - prior.rate))
                        for t in (0, row.duration_s)
                    )
                    > 35
                ):
                    return row
                return replace(
                    row,
                    rechecked=True,
                    reason="Additional speech clips agree on the episode and timing.",
                )
            return replace(
                row,
                method="Speech recheck",
                candidates=matches,
                margin=matches[0].score - matches[1].score if len(matches) > 1 else None,
                reason="Additional speech clips supplied a candidate.",
                **measure(db, track, lead, row.duration_s, stop),
            )
    except ERRORS as exc:
        return replace(row, reason=row.reason + " / Additional clips unavailable: " + str(exc))


def summarize(entries, rows, flags=(), issues=()):
    """Keep file observations and catalog coverage on separate denominators."""
    by_id = {e["id"]: e for e in entries}
    groups = defaultdict(list)
    files = []
    for row in sorted(rows, key=lambda r: r.path.casefold()):
        kind = quality(row)
        top = row.candidates[0] if row.candidates else None
        if top and (
            top.episode_id not in by_id or row.generation != by_id[top.episode_id]["revision"]
        ):
            raise ValueError("Reference catalog changed during audit")
        usable = kind != "Unidentified"
        supported = kind in {"Full", "Part", "Partial"}
        code = f"S{top.season:02d}E{top.episode:02d}" if usable else ""
        note = bool(
            top and (top.reference_file.casefold() in flags or by_id[top.episode_id].get("flagged"))
        )
        item = dict(
            path=row.path,
            code=code,
            season=top.season if usable else None,
            subtitle=top.reference_file if top else "",
            flagged=note,
            alternate_numbers=by_id[top.episode_id].get("alternate_numbers", []) if top else [],
            proposed=proposed_name(row) if kind in {"Full", "Part"} and not note else "",
            naming=name_check(row) if supported else "Review" if usable else "Unidentified",
            coverage=kind,
            relationship=f"Part {row.part} of {row.parts}"
            if row.part
            else row.relationship or row.finding,
            method=row.method,
            regions=top.regions if top else 0,
            rechecked=row.rechecked,
            span_s=top.anchor_span_s if top else 0,
            duration_s=row.duration_s,
            start_s=row.start_s,
            end_s=row.end_s,
            reference_s=row.reference_s,
            audio_checks=row.audio_checks,
            caption_checks=row.caption_checks,
            compared_with=row.compared_with,
            exact_peers=list(row.exact_peers),
            reason=row.reason,
            alternatives=[m.label for m in row.candidates[1:]],
        )
        files.append(item)
        if usable:
            groups[top.episode_id].append((row, item))
    targets = Counter(f["proposed"].casefold() for f in files if f["proposed"])
    episodes = []
    for e in entries:
        pairs = groups[e["id"]]
        parts = defaultdict(set)
        for r, f in pairs:
            if f["coverage"] == "Part":
                parts[r.candidates[0].variant, r.parts].add(r.part)
        if any(f["coverage"] == "Full" for _, f in pairs):
            status = "Full"
        elif any(len(indices) == count for (_, count), indices in parts.items()):
            status = "Parts complete"
        elif any(f["coverage"] in ("Partial", "Part") for _, f in pairs):
            status = "Partial"
        elif pairs:
            status = "Review"
        else:
            status = "Missing candidate"
        episodes.append(
            dict(
                code=f"S{e['season']:02d}E{e['episode']:02d}",
                season=e["season"],
                title=e["title"],
                coverage=status,
                files=len(pairs),
                alternate_numbers=e.get("alternate_numbers", []),
                flagged=e.get("flagged", False) or any(f["flagged"] for _, f in pairs),
            )
        )
    for f in files:
        f["shared_name"] = targets[f["proposed"].casefold()] > 1
    return dict(
        files=files,
        episodes=episodes,
        issues=list(issues),
        show=entries[0]["show"] if entries else "",
        counts=dict(Counter(e["coverage"] for e in episodes)),
        names=dict(Counter(f["naming"] for f in files)),
    )


def catalog(library, folder):
    entries = library.entries()
    if not entries or len({(e["show"], e["year"]) for e in entries}) != 1:
        raise ValueError("Select a subtitle catalog for one series and year")
    flags = flagged_names(folder)
    with library.connection(snapshot=True) as db:
        flagged = {
            ep
            for ep, path in db.execute("SELECT episode_id,origin FROM variants")
            if Path(path).name.casefold() in flags
        }
        if db.execute(
            "SELECT digest FROM variants GROUP BY digest HAVING count(DISTINCT episode_id)>1"
        ).fetchone():
            raise ValueError(
                "Identical subtitle content has different episode numbers. Check the catalog."
            )
    for e in entries:
        e["flagged"] = e["id"] in flagged
    return entries, flags


def phrases(lines):
    tokens = [word for line in lines for word in words(line)]
    return {hash(tuple(tokens[i : i + 5])) for i in range(len(tokens) - 4)}


def compare_numbers(library, entries, videos, subtitles, stop):
    """Find differently numbered copies of a subtitle after video matching, for display only."""
    extra = [
        p for p in discover(videos, ("srt",), -1, stop) if not p.is_relative_to(subtitles.resolve())
    ]
    if not extra:
        return []
    index = defaultdict(list)
    by_id = {e["id"]: e for e in entries}
    lengths = {}
    with library.connection(snapshot=True) as db:
        for variant, episode in db.execute("SELECT id,episode_id FROM variants"):
            checkpoint(stop)
            keys = phrases(
                t
                for (t,) in db.execute(
                    "SELECT text FROM cues WHERE variant=? ORDER BY seq", (variant,)
                )
            )
            lengths[variant] = len(keys)
            pair = (variant, episode)
            for gram in keys:
                index[gram].append(pair)
    skipped = 0
    for path in extra:
        checkpoint(stop)
        match = NUMBER.search(path.stem)
        if not match or not (match[1] or match[3]):
            continue
        claim = (int(match[1] or match[3]), int(match[2] or match[4]))
        try:
            keys = phrases(c.text for c in parse_cues(path.read_bytes()))
        except (OSError, ValueError):
            skipped += 1
            continue
        counts = Counter(pair for gram in keys for pair in index.get(gram, ()))
        if not counts:
            continue
        (variant, episode), hits = counts.most_common(1)[0]
        e = by_id[episode]
        score = hits / max(len(keys), lengths[variant])
        if hits >= 300 and score >= 0.70 and claim != (e["season"], e["episode"]):
            e.setdefault("alternate_numbers", []).append(f"{score:.1%} shared phrases | {path}")
    return [f"{skipped} additional SRT files could not be compared."] if skipped else []


def scan(videos, subtitles, settings, stop, emit=lambda event: None):
    if not videos.is_dir() or not subtitles.is_dir():
        raise ValueError("Select both the video folder and the reference subtitle folder")
    extensions = tuple(
        x
        for x in settings.extensions
        if "." + x.lower() not in (*TEXT_SUFFIXES, ".idx", ".sub", ".sup", ".mks")
    )
    with TemporaryDirectory(prefix="es2-audit-") as directory:
        library = Library(Path(directory) / "catalog.sqlite3")
        engine = Engine(library, replace(settings, extensions=extensions))
        issues = []
        for event in engine.run("build", subtitles, stop, progress=emit):
            if event.detail.startswith("Error:"):
                issues.append(f"{event.path} - {event.detail}")
        entries, flags = catalog(library, subtitles)
        if issues:
            raise ValueError(f"Cannot audit an incomplete catalog. {issues[0]}")
        rows = []
        for event in engine.run("audit", videos, stop):
            rows.append(event.result)
            emit(replace(event, result=None))
        if not rows:
            raise ValueError("No videos found with the configured extensions")
        emit(Progress(0, 0, "", "Rechecking weak matches with fresh speech clips"))
        for i, result in enumerate(rows):
            checkpoint(stop)
            rows[i] = recheck(engine, result, stop)
        emit(Progress(0, 0, "", "Comparing audio, coverage and exact copies"))
        batch = annotate_duplicates(rows, stop)
        emit(Progress(0, 0, "", "Checking alternative SRT numbering"))
        issues.extend(compare_numbers(library, entries, videos, subtitles, stop))
        checkpoint(stop)
        return summarize(entries, batch, flags, issues)
