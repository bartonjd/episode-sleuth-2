"""Independent checks on local time offsets. Never select a title from timing alone."""

from array import array
from math import sqrt
from statistics import median

from . import media
from .model import checkpoint


def align(bits, n, reference, length, stop):
    """Peak normalized correlation of two binary activity patterns."""
    a = bits.bit_count()
    if not n // 12 < a < n - n // 12:
        return 0, 0
    mask = (1 << n) - 1
    best = (0, 0)
    for i in range(length - n + 1):
        if i % 1024 == 0:
            checkpoint(stop)
        sample = (reference >> i) & mask
        b = sample.bit_count()
        if 0 < b < n:
            score = (n * (bits & sample).bit_count() - a * b) / sqrt(a * (n - a) * b * (n - b))
            if score > best[0]:
                best = score, i
    return best


def pattern(cues, length, rate=1):
    result = 0
    for start, end in cues:
        left = max(0, round(start * rate / 250))
        right = min(length, round(end * rate / 250))
        if right > left:
            result |= ((1 << (right - left)) - 1) << left
    return result


def caption_offsets(query, reference, duration, rate, stop):
    """Independently slide five non-overlapping three-minute windows, in quarter seconds."""
    size = round(duration * rate * 4)
    length = round(max(end for _, end in reference) / 250)
    if not 3600 <= size <= 115200 or not 720 <= length <= 115200:
        return []
    target = pattern(reference, length)
    signal = pattern(query, size, rate)
    offsets = []
    for i in range(1, 10, 2):
        start = round(size * i / 10) - 360
        score, pos = align((signal >> start) & ((1 << 720) - 1), 720, target, length, stop)
        if score >= 0.50:
            offsets.append((pos - start) / 4)
    return offsets


def envelope(path, start, duration, stop):
    """An amplitude pattern sampled every 50 ms. No transcript or model required."""
    raw = media.helper(
        [
            "ffmpeg",
            "-v",
            "error",
            *media.INPUT,
            "-ss",
            str(start),
            "-i",
            str(path),
            "-t",
            str(duration),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            "4000",
            "-f",
            "s16le",
            "pipe:1",
        ],
        stop,
    )
    samples = array("h", raw)
    import sys

    if sys.byteorder != "little":
        samples.byteswap()
    energy = [sum(map(abs, samples[i : i + 200])) for i in range(0, len(samples) - 199, 200)]
    threshold = median(energy) if energy else 0
    return sum(1 << i for i, value in enumerate(energy) if value > threshold), len(energy)


def audio_offsets(short, long, duration, predicted, stop):
    """Check three distant fixed audio excerpts against a longer recording."""
    offsets = []
    for fraction in (0.19, 0.49, 0.79):
        start = round(duration * fraction, 2)
        origin = max(0, start + predicted - 100)
        bits, n = envelope(short, start, 18, stop)
        ref, length = envelope(long, origin, 218, stop)
        if n >= 350:
            score, pos = align(bits, n, ref, length, stop)
            if score >= 0.55:
                offsets.append(round(origin + pos / 20 - start, 2))
    return offsets
