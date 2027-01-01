"""Compare fixed subtitle passages without using the query filename."""

from .subtitles import words


def retry_times(db, finalists, duration):
    """Keep three blind controls. Substitute two speech-rich, distinguishing excerpts."""
    default = [duration * f for f in (0.17, 0.37, 0.57, 0.77, 0.97)]
    if len(finalists) < 2 or duration < 600:
        return None
    windows = []
    for lead in finalists[:2]:
        slots = {}
        for start, text in db.execute(
            "SELECT start,text FROM cues WHERE variant=?", (lead.variant,)
        ):
            position = (start / 1000 - lead.offset_s) / lead.rate
            slot = int(position // 12) * 12
            if slot >= 0 and slot + 12 <= duration:
                slots.setdefault(slot, set()).update(w for w in words(text) if len(w) >= 4)
        windows.append(slots)
    a, b = windows
    for i in (1, 3):
        choices = []
        for t in a.keys() & b.keys():
            if (
                abs(t - default[i]) > 0.05 * duration
                or abs(t - duration * (0.3 if i == 1 else 0.7)) < 15
            ):
                continue
            score = min(len(a[t] - b[t]), len(b[t] - a[t]))
            if score >= 4:
                choices.append((score, -abs(t - default[i]), t))
        if choices:
            default[i] = max(choices)[2]
    return default
