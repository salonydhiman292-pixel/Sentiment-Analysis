from __future__ import annotations

import re
from collections import Counter


_WORD_RE = re.compile(r"[A-Za-z][A-Za-z']{1,}")

_STOP = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "but",
    "if",
    "then",
    "else",
    "to",
    "of",
    "in",
    "on",
    "for",
    "with",
    "at",
    "by",
    "from",
    "as",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "it",
    "this",
    "that",
    "these",
    "those",
    "i",
    "we",
    "you",
    "they",
    "he",
    "she",
    "them",
    "his",
    "her",
    "our",
    "your",
    "their",
    "my",
    "me",
    "us",
    "not",
    "no",
    "yes",
    "very",
    "really",
    "just",
    "so",
    "too",
    "can",
    "could",
    "should",
    "would",
    "will",
    "do",
    "does",
    "did",
    "done",
    "have",
    "has",
    "had",
}


def top_terms(text: str, top_k: int = 15) -> list[dict[str, int | str]]:
    words = [w.lower() for w in _WORD_RE.findall(text or "")]
    words = [w for w in words if w not in _STOP and len(w) >= 3]
    counts = Counter(words).most_common(top_k)
    return [{"term": w, "count": int(c)} for w, c in counts]

