"""Trusted reference naming and time-coded SRT/WebVTT input."""

import hashlib
import html
import re
import unicodedata
from pathlib import Path

from .model import Cue, Reference
from .settings import Settings

STAMP = r"(?:(?:\d+):)?\d{2}:\d{2}[,.]\d{3}"
CUE_TIME = re.compile(rf"^({STAMP})\s*-->\s*({STAMP})(?:\s.*)?$", re.MULTILINE)
NUMBER = re.compile(
    r"(?<![a-z0-9])(?:s(?:eason)?[ ._-]*(\d{1,2})[ ._-]*e(?:pisode)?[ ._-]*(\d{1,3})"
    r"|(\d{1,2})x(\d{1,3})|episode[ ._-]*(\d{1,3}))(?!\d)",
    re.I,
)
LANG = {
    "eng": "en",
    "english": "en",
    "en": "en",
    "spa": "es",
    "es": "es",
    "fra": "fr",
    "fre": "fr",
    "fr": "fr",
    "deu": "de",
    "ger": "de",
    "de": "de",
}


def language(code: str) -> str:
    code = code.lower().split("-")[0]
    return LANG.get(code, code or "und")


def decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def millis(stamp: str) -> int:
    parts = list(map(int, re.split(r"[:,.]", stamp)))
    h, m, s, ms = ([0] + parts)[-4:]
    if m >= 60 or s >= 60 or h > 999:
        raise ValueError("Invalid subtitle timestamp")
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def parse_cues(data: bytes) -> tuple[Cue, ...]:
    text = decode(data).replace("\r\n", "\n").replace("\r", "\n")
    cues = []
    for block in re.split(r"\n[ \t]*\n+", text.strip()):
        lines = block.strip().splitlines()
        if not lines or lines[0].startswith(("NOTE ", "STYLE", "REGION")):
            continue
        pos = next((i for i, line in enumerate(lines[:2]) if "-->" in line), None)
        if pos is None:
            continue
        match = CUE_TIME.fullmatch(lines[pos].strip())
        if not match:
            continue
        start, end = map(millis, match.groups())
        raw = "\n".join(lines[pos + 1 :]).strip()
        if end > start and raw:
            cues.append(Cue(start, end, raw))
    if not cues:
        raise ValueError("No valid timed cues found")
    return tuple(sorted(set(cues), key=lambda c: (c.start, c.end, c.text)))


def words(text: str) -> list[str]:
    plain = html.unescape(re.sub(r"<[^>]*>|\{\\[^}]*\}|\[[^\]]*\]", " ", text))
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", plain).casefold())


def bigrams(cues: tuple[Cue, ...]):
    previous = None
    for i, cue in enumerate(cues):
        tokens = words(cue.text)
        if not tokens:
            previous = None
            continue
        if previous is not None and 0 <= cue.start - cues[i - 1].end <= 1200:
            yield previous + " " + tokens[0], i
        for j in range(1, len(tokens)):
            yield tokens[j - 1] + " " + tokens[j], i
        previous = tokens[-1]


def reference(path: Path, settings: Settings, show_override: str = "") -> Reference:
    stem = path.stem
    suffix = stem.rsplit(".", 1)[-1].lower()
    lang = settings.language
    if suffix in LANG:
        stem = stem.rsplit(".", 1)[0]
    if lang == "auto":
        lang = language(suffix) if suffix in LANG else "und"
    matches = list(NUMBER.finditer(stem))
    if len(matches) != 1:
        raise ValueError("Expected one episode number, for example S02E03")
    match = matches[0]
    tail = stem[match.end() :]
    if re.match(r"^(?:e\d|[ ._-]*[-+&][ ._-]*(?:e?\d|s\d))", tail, re.I):
        raise ValueError("Multiple episode claims require manual review")
    season = match[1] or match[3]
    if not season:
        folder = re.fullmatch(r"season[ _.-]*(\d+)", path.parent.name, re.I)
        if not folder:
            raise ValueError("Episode number requires a season folder")
        season = folder[1]
    show = show_override.strip() or stem[: match.start()].strip(" -._")
    year = re.search(r"\((\d{4})\)$", show)
    if year:
        show = show[: year.start()].strip()
    show = re.sub(r"[._]+", " ", show).strip()
    if not show:
        raise ValueError("Supply a show title for this reference")
    data = path.read_bytes()
    title = re.split(r"(?i)[ ._-]+(?:720p|1080p|2160p|web-dl|bluray|hdtv)\b", tail)[0]
    return Reference(
        path.resolve(),
        hashlib.sha256(data).hexdigest(),
        show,
        int(year[1]) if year else None,
        int(season),
        int(match[2] or match[4] or match[5]),
        title.strip(" -._").replace(".", " "),
        lang,
        parse_cues(data),
    )
