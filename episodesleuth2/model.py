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
    reference_file: str = ""
    approximate: bool = False
    anchor_span_s: float = 0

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
    conflict: bool = False
    duplicate: bool = False
    reference_s: float = 0
    start_s: float = 0
    end_s: float = 0
    caption_checks: int = 0
    audio_checks: int = 0
    relationship: str = ""
    part: int = 0
    parts: int = 0
    exact_peers: tuple[str, ...] = ()
    compared_with: str = ""
    rechecked: bool = False

    @property
    def finding(self):
        """Describe the evidence separately from the approval required for file changes."""
        if self.conflict:
            return "Conflict"
        if self.exact_peers and not self.reason.startswith("Error:"):
            return "Exact copy"
        if not self.candidates:
            return "Error" if self.reason.startswith("Error:") else "No match"
        if self.margin is not None and self.margin < 0.10:
            return "Close call"
        if self.method.startswith("Sidecar"):
            return "Sidecar only"
        if self.relationship:
            return self.relationship
        return "Matched"


@dataclass(frozen=True)
class Progress:
    completed: int
    total: int
    path: str
    detail: str
    result: Result | None = None
    batch: tuple[Result, ...] = ()
    audit_summary: str = ""
