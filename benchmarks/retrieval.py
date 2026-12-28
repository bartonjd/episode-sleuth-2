"""Disposable positional retrieval experiment. The ranker receives opaque IDs and timed text."""

import html
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import pairwise

TIME = re.compile(r"(\d+):(\d{2}):(\d{2})[,.](\d{3})\s*-->")
WORDS = re.compile(r"[^\W_]+", re.UNICODE)


def cues(srt):
    result = []
    for block in re.split(r"\n\s*\n", srt.replace("\r", "").strip()):
        m = TIME.search(block)
        if not m:
            continue
        h, minute, second, millis = map(int, m.groups())
        text = block[m.end() :].partition("\n")[2]
        text = re.sub(r"<[^>]*>|\[[^\]]*\]", " ", html.unescape(text))
        words = WORDS.findall(text.casefold())
        if words:
            result.append((h * 3600 + minute * 60 + second + millis / 1000, words))
    return result


@lru_cache(maxsize=65536)
def soundex(word):
    groups = ("bfpv", "cgjkqsxz", "dt", "l", "mn", "r")

    def code(letter):
        return next((str(i) for i, group in enumerate(groups, 1) if letter in group), "")

    digits, last = [], code(word[0])
    for letter in word[1:]:
        current = code(letter)
        if current and current != last:
            digits.append(current)
        last = current
    return (word[0] + "".join(digits) + "000")[:4]


def features(words, channel):
    if channel == "char":
        return {w[i : i + 4] for w in words for i in range(len(w) - 3)}
    tokens = [soundex(w) for w in words] if channel == "phonetic" else words
    return set(pairwise(tokens))


def bins(timed, width=12):
    sections = defaultdict(list)
    for t, words in timed:
        sections[int(t // width) * width].extend(words)
    return sorted(sections.items())


class Index:
    def __init__(self, variants, channel):
        self.channel = channel
        postings = defaultdict(list)
        self.episode = {}
        for variant, episode, timed in variants:
            self.episode[variant] = episode
            for when, words in bins(timed):
                for gram in features(words, channel):
                    postings[gram].append((variant, when))
        n = len(set(self.episode.values()))
        self.hits = {}
        for gram, positions in postings.items():
            df = len({self.episode[v] for v, _ in positions})
            if df <= max(8, n * 0.15) and len(positions) <= 128:
                self.hits[gram] = (1 + math.log((n + 1) / (df + 1)), positions)

    def rank(self, regions):
        anchors, votes = defaultdict(Counter), Counter()
        for region, (when, words) in enumerate(regions):
            for gram in sorted(features(words, self.channel)):
                if gram not in self.hits:
                    continue
                weight, positions = self.hits[gram]
                seen = set()
                for v, t in positions:
                    anchors[v][region, when, t] += weight
                    if v not in seen:
                        votes[v] += weight
                        seen.add(v)
        raw = {}
        for v, score in votes.items():
            ep = self.episode[v]
            raw[ep] = max(raw.get(ep, 0), score)
        shortlist = sorted(raw, key=raw.get, reverse=True)[:32]
        verified = {}
        for v, points in anchors.items():
            ep = self.episode[v]
            if ep not in shortlist:
                continue
            best = (0, 0.0)
            for slope in (0.96, 1.0, 25 / 24):
                hypotheses = defaultdict(dict)
                for (region, q, t), weight in points.items():
                    offset = round((t - slope * q) / 12)
                    by_region = hypotheses[offset]
                    by_region[region] = max(by_region.get(region, 0), weight)
                for support in hypotheses.values():
                    if len(support) >= 2:
                        best = max(best, (len(support), sum(support.values())))
            if best[0] and best > verified.get(ep, (0, 0.0)):
                verified[ep] = best
        ranking = sorted(verified, key=verified.get, reverse=True)
        return shortlist, ranking, verified
