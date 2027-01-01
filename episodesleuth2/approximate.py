"""Fallback verification of ordered content words near uncommon exact anchors."""

from collections import Counter, defaultdict
from functools import lru_cache

from .model import checkpoint
from .subtitles import words


def similar(a, b):
    """Accept one insertion, deletion or substitution in a longer word."""
    if a == b:
        return True
    if min(len(a), len(b)) < 5 or abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    for i, char in enumerate(a):
        if char != b[i]:
            return (a[i + 1 :] if len(a) == len(b) else a[i:]) == b[i + 1 :]
    return True


def ordered(query, reference):
    """Local subsequence with gaps for dropped or inserted speech tokens."""
    previous = [()] * (len(reference) + 1)
    for word in query:
        current = [()]
        for j, other in enumerate(reference):
            best = max(previous[j + 1], current[-1], key=len)
            if similar(word, other) and len(previous[j]) + 1 > len(best):
                best = previous[j] + (word,)
            current.append(best)
        previous = current
    return previous[-1]


def content(text):
    return [w for w in words(text) if 4 <= len(w) <= 40]


def fallback(db, track, variants, show_episodes, stop):
    cues = track.cues
    first = cues[0].start
    width = max(30000, (cues[-1].end - first) // 12 + 1)
    samples = defaultdict(list)
    for i, cue in enumerate(cues):
        tokens = tuple(dict.fromkeys(content(cue.text)))[:32]
        if len(tokens) >= 4:
            samples[(cue.start - first) // width].append((tokens, i))

    @lru_cache(maxsize=240)
    def locations(word):
        # Use the existing (gram,variant,seq) index. Skip very frequent anchors.
        rows = list(
            db.execute(
                """SELECT variant,seq FROM postings
            WHERE gram>=? AND gram<? LIMIT 65""",
                (word + " ", word + "!"),
            )
        )
        if len(rows) > 64:
            return []
        rows = [(v, s) for v, s in rows if v in variants]
        series = defaultdict(set)
        for v, _ in rows:
            series[variants[v]["show_id"]].add(variants[v]["episode_id"])
        common = {
            k
            for k, eps in series.items()
            if len(eps) >= 3 and len(eps) * 4 >= len(show_episodes[k])
        }
        return [(v, s) for v, s in rows if variants[v]["show_id"] not in common]

    points = defaultdict(list)
    vocabulary = set()
    for region, entries in samples.items():
        for tokens, index in sorted(entries, key=lambda pair: -len(pair[0]))[:5]:
            checkpoint(stop)
            cue = cues[index]
            vocabulary.update(tokens)
            anchors = Counter()
            for token in sorted(tokens, key=len, reverse=True)[:6]:
                if len(token) >= 5:
                    anchors.update(locations(token))
            for (variant, seq), _ in anchors.most_common(32):
                window = list(
                    db.execute(
                        """SELECT seq,start,text FROM cues
                            WHERE variant=? AND seq BETWEEN ? AND ? ORDER BY seq""",
                        (variant, seq - 5, seq + 5),
                    )
                )
                timestamp = next(t for s, t, _ in window if s == seq)
                radius = min(14000, max(3500, cue.end - cue.start))
                nearby = [
                    w
                    for _, t, line in window
                    if abs(t - timestamp) <= radius
                    for w in content(line)
                ][:72]
                if len(nearby) < 4:
                    continue
                aligned = ordered(tokens, nearby)
                if len(aligned) < 4 or len(aligned) < min(8, len(tokens) * 0.45):
                    continue
                for word in aligned:
                    points[variant].append((word, region, cue.start, timestamp, seq, 1.0))
    return points, len(vocabulary)
