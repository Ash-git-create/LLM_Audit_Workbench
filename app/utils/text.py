from __future__ import annotations

import re
from collections import Counter
from difflib import SequenceMatcher


STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "to",
    "what",
    "when",
    "where",
    "which",
    "who",
    "why",
    "with",
}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def tokenize(text: str, *, include_stopwords: bool = False) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9%\\-]+", normalize_text(text))
    if include_stopwords:
        return tokens
    return [token for token in tokens if token not in STOPWORDS]


def token_counter(text: str) -> Counter[str]:
    return Counter(tokenize(text))


def split_sentences(text: str) -> list[str]:
    if not text.strip():
        return []
    parts = [
        segment.strip()
        for segment in re.split(r"(?<=[.!?])\\s+|\\n+", text)
        if segment.strip()
    ]
    return parts or [text.strip()]


def lexical_overlap_score(left: str, right: str) -> float:
    left_tokens = set(tokenize(left))
    right_tokens = set(tokenize(right))
    if not left_tokens or not right_tokens:
        return 0.0
    intersection = len(left_tokens & right_tokens)
    union = len(left_tokens | right_tokens)
    return intersection / union if union else 0.0


def containment_score(candidate: str, source: str) -> float:
    candidate_tokens = tokenize(candidate)
    if not candidate_tokens:
        return 0.0
    source_counts = token_counter(source)
    supported = sum(1 for token in candidate_tokens if source_counts[token] > 0)
    return supported / len(candidate_tokens)


def sequence_similarity(left: str, right: str) -> float:
    if not left.strip() or not right.strip():
        return 0.0
    return SequenceMatcher(a=normalize_text(left), b=normalize_text(right)).ratio()


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(value, upper))


def word_count(text: str) -> int:
    return len(tokenize(text, include_stopwords=True))
