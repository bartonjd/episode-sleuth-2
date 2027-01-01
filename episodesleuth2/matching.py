"""Rank distinct episodes by rare, temporally consistent dialogue. Scores are uncalibrated."""

import math
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from threading import Event

from .approximate import fallback
from .model import Match, Track, checkpoint
from .subtitles import bigrams

RATES = (1.0, 25 / 24, 24 / 25, 25 / 23.976, 23.976 / 25)


def distinct_variants(db, language):
    """Collapse identical subtitle bytes filed both with and without a series year."""
    groups = defaultdict(list)
    for row in db.execute("""SELECT v.id AS variant,v.language,v.origin,v.digest,
                              e.id AS episode_id,s.name,s.year,e.show_id,
                              e.season,e.episode,e.title FROM variants v
                              JOIN episodes e ON e.id=v.episode_id JOIN shows s ON s.id=e.show_id"""):
        if language not in ("und", "generic", "auto") and row["language"] not in (
            "und",
            "generic",
            language,
        ):
            continue
        title = re.sub(r"\s*\(\s*1\s*&\s*2\s*\)\s*$", "", row["title"]).strip().casefold()
        key = (row["name"].casefold(), row["season"], row["episode"], title, row["digest"])
        groups[key].append(row)
    for group in groups.values():
        years = {r["year"] for r in group if r["year"]}
        if len(years) == 1:
            group = [r for r in group if r["year"]]
        yield from group


def _observations(track: Track):
    # Cap query work by distributing samples across dialogue, including both ends.
    cues = track.cues
    if not cues:
        return {}
    start = cues[0].start
    width = max(30000, (cues[-1].end - start) // 12 + 1)
    seen = set()
    used = Counter()
    query = {}
    for gram, i in bigrams(cues):
        t = cues[i].start
        region = (t - start) // width
        if gram in seen or used[region] >= 48:
            continue
        seen.add(gram)
        used[region] += 1
        query[gram] = (region, i, t)
    return query


def _consensus(points, min_regions=2, minimum_hits=2):
    # Offset votes are capped at one occurrence per gram, both in fitting and scoring.
    best = ()
    for rate in RATES:
        votes = defaultdict(dict)
        for gram, _region, q, r, _seq, weight in points:
            bucket = round((r - rate * q) / 5000)
            votes[bucket][gram] = weight
        for bucket in sorted(votes, key=lambda b: sum(votes[b].values()), reverse=True)[:2]:
            offset = bucket * 5000
            chosen = {}
            for gram, region, q, r, seq, weight in points:
                residual = abs(r - rate * q - offset)
                if residual <= 4500 and (gram not in chosen or residual < chosen[gram][0]):
                    chosen[gram] = (residual, region, q, r, seq, weight)
            regions = defaultdict(list)
            for hit in chosen.values():
                regions[hit[1]].append(hit)
            # Adjacent boundary hits should not manufacture independent regions.
            anchors = []
            support = 0
            for region in sorted(regions):
                hits = regions[region]
                if len(hits) < minimum_hits:
                    continue
                anchor = min(hits, key=lambda h: h[0])
                if anchors and (anchor[2] - anchors[-1][2] < 20000 or anchor[3] <= anchors[-1][3]):
                    continue
                anchors.append(anchor)
                support += sum(h[-1] for h in hits)
            if len(anchors) >= min_regions and (not best or support > best[0]):
                best = (support, rate, offset, anchors)
    return best


def rank(
    db: sqlite3.Connection, track: Track, stop: Event, *, allow_fallback=True
) -> tuple[Match, ...]:
    query = _observations(track)
    if not query:
        return ()
    # A shared intro and closing can account for two regions of a full episode.
    # Require a quarter of usable regions for dense captions. Keep the two-anchor
    # floor for short text, sparse bitmap tracks and five-window speech.
    available = Counter(region for region, _, _ in query.values())
    min_regions = max(2, math.ceil(sum(n >= 2 for n in available.values()) / 4))
    n = db.execute("SELECT count(*) FROM episodes").fetchone()[0]
    variants = {}
    show_episodes = defaultdict(set)
    for row in distinct_variants(db, track.language):
        variants[row["variant"]] = row
        show_episodes[row["show_id"]].add(row["episode_id"])
    hits = defaultdict(list)
    grams = list(query)
    for start in range(0, len(grams), 100):
        checkpoint(stop)
        batch = grams[start : start + 100]
        marks = ",".join("?" for _ in batch)
        for gram, variant, seq, t in db.execute(
            f"""SELECT p.gram,p.variant,p.seq,c.start FROM postings p
            JOIN cues c ON p.variant=c.variant AND p.seq=c.seq WHERE p.gram IN ({marks})""",
            batch,
        ):
            if variant in variants and len(hits[gram]) < 129:
                hits[gram].append((variant, seq, t))
    possible = 0.0
    raw = Counter()
    points = defaultdict(list)
    for gram, (region, _, q) in query.items():
        positions = hits[gram]
        df = len({variants[v]["episode_id"] for v, _, _ in positions})
        if len(positions) > 128 or df > max(8, n * 0.15):
            continue
        # A theme can be rare in the entire library but common within one show.
        # Count each canonical episode once, even with several reference cuts.
        if min_regions >= 3 and df >= 3:
            within = defaultdict(set)
            for v, _, _ in positions:
                within[variants[v]["show_id"]].add(variants[v]["episode_id"])
            shared = {
                show
                for show, eps in within.items()
                if len(eps) >= 3 and len(eps) * 4 >= len(show_episodes[show])
            }
            positions = [p for p in positions if variants[p[0]]["show_id"] not in shared]
        weight = 1 + math.log((n + 1) / (df + 1)) if n >= 3 else 1
        possible += weight
        for v in {v for v, _, _ in positions}:
            raw[v] += weight
        for v, seq, t in positions:
            points[v].append((gram, region, q, t, seq, weight))
    best = _verify(db, track, stop, variants, points, raw, possible, min_regions, False)
    if best or not allow_fallback:
        return best
    fuzzy, total = fallback(db, track, variants, show_episodes, stop)
    counts = Counter({v: len(group) for v, group in fuzzy.items()})
    return _verify(db, track, stop, variants, fuzzy, counts, total, min_regions, True)


def _verify(db, track, stop, variants, points, raw, possible, min_regions, approximate):
    best = {}
    query_lines = {cue.start: cue.text for cue in track.cues}
    for v, _ in raw.most_common():
        checkpoint(stop)
        row = variants[v]
        ep = row["episode_id"]
        if len(best) >= 32 and ep not in best:
            continue
        fit = _consensus(points[v], min_regions, 4 if approximate else 2)
        if not fit:
            continue
        support, rate, offset, anchors = fit
        score = round(support / possible, 6)
        if ep in best and best[ep].score >= score:
            continue
        examples = []
        for _, _, q, r, seq, _ in anchors[:4]:
            line = db.execute(
                "SELECT text FROM cues WHERE variant=? AND seq=?", (v, seq)
            ).fetchone()[0]
            examples.append((q, r, query_lines[q], line))
        show = row["name"] + (f" ({row['year']})" if row["year"] else "")
        best[ep] = Match(
            ep,
            show,
            row["season"],
            row["episode"],
            row["title"],
            score,
            len(anchors),
            offset / 1000,
            rate,
            v,
            row["language"],
            tuple(examples),
            Path(row["origin"]).name,
            approximate,
            (anchors[-1][2] - anchors[0][2]) / 1000,
        )
    return tuple(sorted(best.values(), key=lambda c: (-c.score, -c.regions, c.episode_id))[:5])


def reason(candidates: tuple[Match, ...], conflict: bool) -> str:
    if conflict:
        return "Conflicting tracks point to different episodes"
    if not candidates:
        return "No consistent dialogue match in the selected library"
    if len(candidates) > 1 and candidates[0].score - candidates[1].score < 0.10:
        return "Close alternatives require review"
    return (
        "Dialogue matched. Verify the proposed name before confirming. Confidence is uncalibrated."
    )
