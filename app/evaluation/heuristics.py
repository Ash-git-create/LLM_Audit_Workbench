from __future__ import annotations

import re

from app.utils.text import clamp, containment_score, split_sentences, tokenize, word_count


def extract_unsupported_markers(sentence: str, context: str) -> list[str]:
    sentence_tokens = tokenize(sentence)
    context_tokens = set(tokenize(context, include_stopwords=True))
    markers: list[str] = []

    numeric_markers = re.findall(r"\b\d+(?:\.\d+)?%?\b", sentence)
    lowered_context = context.lower()
    for marker in numeric_markers:
        if marker.lower() not in lowered_context and marker not in markers:
            markers.append(marker)

    for token in sentence_tokens:
        if len(token) < 6:
            continue
        if token not in context_tokens and token not in markers:
            markers.append(token)

    return markers[:5]


def groundedness_analysis(output: str, reference_context: str) -> tuple[float | None, list[dict[str, object]], dict[str, object]]:
    if not reference_context.strip():
        return None, [], {"reason": "No reference context provided."}

    sentences = [sentence for sentence in split_sentences(output) if word_count(sentence) >= 3]
    if not sentences:
        return 0.0, [], {"reason": "Output had no scorable sentences."}

    sentence_scores: list[float] = []
    unsupported_claims: list[dict[str, object]] = []

    for sentence in sentences:
        coverage = containment_score(sentence, reference_context)
        markers = extract_unsupported_markers(sentence, reference_context)
        penalty = min(0.45, 0.12 * len(markers))
        sentence_score = clamp(coverage - penalty)
        sentence_scores.append(sentence_score)
        if markers:
            unsupported_claims.append(
                {
                    "sentence": sentence,
                    "markers": markers,
                    "support_score": round(sentence_score, 3),
                }
            )

    groundedness = round(sum(sentence_scores) / len(sentence_scores), 4)
    details = {
        "sentence_count": len(sentences),
        "average_sentence_support": groundedness,
        "unsupported_sentence_count": len(unsupported_claims),
    }
    return groundedness, unsupported_claims, details


def hallucination_risk_score(
    *,
    groundedness: float | None,
    semantic_similarity: float | None,
    unsupported_claims: list[dict[str, object]],
    format_compliance: float,
    output_length_words: int,
    reference_context_length_words: int,
) -> tuple[float, str]:
    risk = 0.05
    if groundedness is not None:
        risk += (1 - groundedness) * 0.45
    if semantic_similarity is not None and semantic_similarity < 0.65:
        risk += (0.65 - semantic_similarity) * 0.30
    risk += min(0.25, 0.08 * len(unsupported_claims))
    if format_compliance < 1.0:
        risk += 0.05
    if reference_context_length_words and output_length_words > reference_context_length_words:
        risk += 0.05

    risk = round(clamp(risk), 4)
    if risk >= 0.7:
        return risk, "high"
    if risk >= 0.35:
        return risk, "medium"
    return risk, "low"
