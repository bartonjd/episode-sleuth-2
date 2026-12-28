"""Shared engine contracts. Times are integer milliseconds unless marked in seconds."""

from dataclasses import dataclass
from pathlib import Path
from threading import Event


class Cancelled(Exception):
    """The caller requested a stop at the next safe checkpoint."""


def checkpoint(stop: Event):
    if stop.is_set():
        raise Cancelled()


@dataclass(frozen=True, slots=True)
class Cue:
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Reference:
    path: Path
    digest: str
    show: str
    year: int | None
    season: int
    episode: int
    title: str
    language: str
    cues: tuple[Cue, ...]


@dataclass(frozen=True)
class Track:
    method: str
    language: str
    cues: tuple[Cue, ...]
    backend: str = "CPU"


@dataclass(frozen=True)
class Match:
    episode_id: int
    show: str
    season: int
    episode: int
    title: str
    score: float
    regions: int
    offset_s: float
    rate: float
    variant: int
    language: str
    samples: tuple[tuple[int, int, str, str], ...]

    @property
    def label(self):
        return f"{self.show} - S{self.season:02d}E{self.episode:02d} - {self.title}".rstrip(" -")


@dataclass(frozen=True)
class Result:
    path: str
    status: str
    reason: str
    method: str = ""
    duration_s: float | None = None
    elapsed_s: float = 0
    candidates: tuple[Match, ...] = ()
    confidence: float | None = None
    margin: float | None = None
    backend: str = "CPU"
    generation: int = 0
    cached: bool = False
    sources: tuple[str, ...] = ()


@dataclass(frozen=True)
class Progress:
    completed: int
    total: int
    path: str
    detail: str
    result: Result | None = None
