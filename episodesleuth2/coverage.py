"""Compare files within one scan. The reference clock comes from dialogue matches."""

from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from statistics import median

from .alignment import audio_offsets, caption_offsets
from .model import checkpoint
from .organize import checksum, identity


def measure(db, track, match, duration, stop):
    reference = list(db.execute("SELECT start,end FROM cues WHERE variant=?", (match.variant,)))
    if not duration or not reference:
        return {}
    length = max(end for _, end in reference) / 1000
    offset = match.offset_s
    close = []
    if track.method.startswith("Embedded"):
        offsets = caption_offsets(
            [(c.start, c.end) for c in track.cues], reference, duration, match.rate, stop
        )
        close = [value for value in offsets if abs(value - offset) <= 35]
        if len(close) >= 3:
            offset = median(close)
    return dict(
        reference_s=length,
        start_s=max(0, offset),
        end_s=min(length, offset + duration * match.rate),
        caption_checks=len(close),
    )


def identical(rows, stop):
    sizes = defaultdict(list)
    for row in rows:
        try:
            path = Path(row.path)
            if size := path.stat().st_size:
                sizes[size].append(path)
        except OSError:
            continue
    peers = {}
    for paths in sizes.values():
        if len(paths) < 2:
            continue
        groups = defaultdict(list)
        for path in paths:
            try:
                before = identity(path)
                digest = checksum(path, stop)
                if identity(path) == before:
                    groups[digest].append(str(path))
            except (ValueError, OSError):
                continue
        for group in groups.values():
            if len(group) > 1:
                for name in group:
                    peers[name] = tuple(sorted(set(group) - {name}))
    return peers


def span(row):
    return row.end_s - row.start_s


def same(a, b):
    overlap = min(a.end_s, b.end_s) - max(a.start_s, b.start_s)
    return overlap >= 0.90 * max(span(a), span(b))


def partition(rows):
    """Require a chain covering both ends with only small gaps or recaps."""
    if len(rows) < 2:
        return False
    length = rows[0].reference_s
    if rows[0].start_s > 0.06 * length or rows[-1].end_s < 0.94 * length:
        return False
    covered = span(rows[0])
    for a, b in zip(rows, rows[1:], strict=False):
        gap = b.start_s - a.end_s
        short = min(span(a), span(b))
        if not -0.15 * short <= gap <= 0.10 * short:
            return False
        covered += span(b) + min(0, gap)
    return covered >= 0.90 * length


def compare(rows, stop):
    # Use the longest supported recording as a common clock. Limit to one
    # comparison per additional recording even when there are many copies.
    anchor = max(rows, key=lambda r: (span(r), r.candidates[0].regions))
    verified = {}
    for row in rows:
        checkpoint(stop)
        if row is anchor or row.exact_peers and anchor.path in row.exact_peers:
            continue
        if min(row.end_s, anchor.end_s) - max(row.start_s, anchor.start_s) < 0.85 * span(row):
            continue
        lead = row.candidates[0]
        other = anchor.candidates[0]
        if abs(lead.rate - other.rate) > 0.002:
            continue
        predicted = (lead.offset_s - other.offset_s) / other.rate
        try:
            offsets = audio_offsets(row.path, anchor.path, row.duration_s, predicted, stop)
        except (OSError, RuntimeError, ValueError):
            continue
        checks = sum(abs(t - predicted) <= 60 for t in offsets)
        if checks >= 2:
            for a, b in ((row, anchor), (anchor, row)):
                if checks > verified.get(a.path, (0, ""))[0]:
                    verified[a.path] = checks, b.path
    return verified


def annotate_duplicates(results, stop):
    """Batch-only evidence, kept outside the decision cache."""
    peers = identical(results, stop)
    updated = {
        r.path: replace(r, exact_peers=peers.get(r.path, ()), duplicate=r.path in peers)
        for r in results
    }
    groups = defaultdict(list)
    for row in updated.values():
        if (
            row.candidates
            and not row.conflict
            and not row.method.startswith("Sidecar")
            and (row.margin is None or row.margin >= 0.10)
        ):
            lead = row.candidates[0]
            groups[row.generation, lead.episode_id, lead.variant].append(row)
    for group in groups.values():
        eligible = []
        for row in group:
            if len(group) > 1:
                updated[row.path] = replace(row, relationship="Shared title")
            if not row.duration_s or row.reference_s < 180 or span(row) <= 0:
                continue
            if span(row) < 0.85 * row.reference_s:
                updated[row.path] = replace(row, relationship="Partial")
            if (
                span(row) >= max(90, 0.12 * row.reference_s)
                and span(row) >= 0.80 * row.duration_s * row.candidates[0].rate
            ):
                eligible.append(row)
        if len(eligible) < 2:
            continue
        verified = compare(eligible, stop)
        full = []
        pieces = []
        for row in sorted(eligible, key=lambda r: r.start_s):
            checks, other = verified.get(row.path, (0, ""))
            row = replace(row, audio_checks=checks, compared_with=other)
            lead = row.candidates[0]
            if (
                not checks
                and not row.rechecked
                and (
                    lead.approximate
                    or lead.regions < 3
                    or lead.anchor_span_s < row.duration_s * 0.35
                )
                and row.caption_checks < 3
            ):
                continue
            updated[row.path] = replace(row, relationship="Overlap")
            if span(row) >= 0.90 * row.reference_s:
                full.append(row)
            else:
                pieces.append(row)
        if len(full) + len(pieces) < 2:
            for row in full + pieces:
                updated[row.path] = replace(
                    row, relationship="Shared title" if row in full else "Partial"
                )
            continue
        clusters = []
        for piece in pieces:
            if not clusters or not same(piece, clusters[-1][0]):
                clusters.append([])
            clusters[-1].append(piece)
        complete = partition([cluster[0] for cluster in clusters])
        for index, cluster in enumerate(clusters, 1):
            for row in cluster:
                if complete:
                    updated[row.path] = replace(
                        row, relationship="Part", part=index, parts=len(clusters)
                    )
                elif len(cluster) > 1:
                    updated[row.path] = replace(row, relationship="Same coverage")
                elif len(full) or len(pieces) == 1:
                    updated[row.path] = replace(row, relationship="Partial")
        for row in full:
            label = "Combined" if complete else "Same coverage" if len(full) > 1 else "Full length"
            updated[row.path] = replace(
                row, relationship=label, parts=len(clusters) if complete else 0
            )
    return [updated[r.path] for r in results]
