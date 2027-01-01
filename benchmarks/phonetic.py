"""Isolated phonetic trial. Kept outside the production matcher."""


def sounds(word):
    """Coarse English consonant classes for a single disputed word."""
    word = word.replace("ph", "f").replace("ck", "k")
    codes = []
    for letter in word:
        for group in ("bfpv", "cgjkqsxz", "dt", "l", "mn", "r"):
            if letter in group and (not codes or codes[-1] != group):
                codes.append(group)
    return tuple(codes)


def anchored(query, reference):
    """Allow one sound-alike between two different exact neighbors."""
    for i in range(1, len(query) - 1):
        left, word, right = query[i - 1 : i + 2]
        if left == right or len(word) < 5 or not word.isascii():
            continue
        for j in range(1, len(reference) - 1):
            other = reference[j]
            if reference[j - 1] != left or reference[j + 1] != right or word == other:
                continue
            if (
                len(other) >= 5
                and other.isascii()
                and len(sounds(word)) >= 3
                and sounds(word) == sounds(other)
            ):
                return i, j
    return None
