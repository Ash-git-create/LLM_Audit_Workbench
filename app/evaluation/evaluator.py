from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from app.config import Settings
from app.evaluation.format_checks import check_format
from app.evaluation.heuristics import groundedness_analysis, hallucination_risk_score
from app.models.entities import EvaluationResult
from app.utils.text import clamp, lexical_overlap_score, sequence_similarity, word_count


LOGGER = logging.getLogger(__name__)


class SimilarityBackend:
    def __init__(self, *, enabled: bool, model_name: str) -> None:
        self.enabled = enabled
        self.model_name = model_name
        self._model: Any | None = None
        self._load_error: str | None = None

    def _load_model(self) -> Any | None:
        if not self.enabled:
            return None
        if self._load_error is not None:
            return None
        if self._model is not None:
            return self._model

        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        except Exception as error:  # pragma: no cover - exercised only with optional dependency issues.
            self._load_error = str(error)
            LOGGER.warning("Embedding model unavailable, falling back to lexical heuristics: %s", error)
            return None
        return self._model

    def similarity(self, left: str, right: str) -> float:
        lexical_fallback = clamp(
            0.55 * sequence_similarity(left, right) + 0.45 * lexical_overlap_score(left, right)
        )
        if not self.enabled:
            return round(lexical_fallback, 4)

        model = self._load_model()
        if model is None:
            return round(lexical_fallback, 4)

        try:
            embeddings = model.encode(
                [left, right],
                convert_to_tensor=True,
                normalize_embeddings=True,
            )
            semantic_value = float((embeddings[0] @ embeddings[1]).item())
            blended = clamp(0.25 * lexical_fallback + 0.75 * semantic_value)
            return round(blended, 4)
        except Exception as error:  # pragma: no cover - hardware or dependency edge case.
            LOGGER.warning("Embedding similarity failed, falling back to lexical heuristics: %s", error)
            return round(lexical_fallback, 4)

    @property
    def status(self) -> str:
        if not self.enabled:
            return "disabled"
        if self._load_error:
            return f"fallback:{self._load_error}"
        if self._model is None:
            return "lazy"
        return "loaded"


class EvaluationEngine:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.similarity_backend = SimilarityBackend(
            enabled=settings.enable_embeddings,
            model_name=settings.embedding_model_id,
        )

    def evaluate(
        self,
        *,
        input_query: str,
        model_output: str,
        reference_answer: str = "",
        reference_context: str = "",
        expected_format: str = "",
        latency_ms: float,
        prompt_tokens: int,
        output_tokens: int,
    ) -> EvaluationResult:
        lexical_query_overlap = lexical_overlap_score(input_query, model_output)
        query_similarity = self.similarity_backend.similarity(input_query, model_output)
        answer_relevance = round(clamp(0.35 * lexical_query_overlap + 0.65 * query_similarity), 4)

        semantic_similarity = None
        if reference_answer.strip():
            reference_overlap = lexical_overlap_score(reference_answer, model_output)
            reference_similarity = self.similarity_backend.similarity(reference_answer, model_output)
            semantic_similarity = round(clamp(0.30 * reference_overlap + 0.70 * reference_similarity), 4)

        format_result = check_format(model_output, expected_format or None)
        groundedness, unsupported_claims, groundedness_details = groundedness_analysis(
            model_output,
            reference_context,
        )
        hallucination_risk, risk_bucket = hallucination_risk_score(
            groundedness=groundedness,
            semantic_similarity=semantic_similarity,
            unsupported_claims=unsupported_claims,
            format_compliance=format_result.score,
            output_length_words=word_count(model_output),
            reference_context_length_words=word_count(reference_context),
        )

        weighted_scores: dict[str, tuple[float, float]] = {
            "answer_relevance": (answer_relevance, 0.25),
            "format_compliance": (format_result.score, 0.15),
        }
        if semantic_similarity is not None:
            weighted_scores["semantic_similarity"] = (semantic_similarity, 0.30)
        if groundedness is not None:
            weighted_scores["groundedness"] = (groundedness, 0.30)

        weight_total = sum(weight for _, weight in weighted_scores.values()) or 1.0
        overall_score = round(
            sum(score * weight for score, weight in weighted_scores.values()) / weight_total,
            4,
        )

        flags: list[str] = []
        if expected_format and not format_result.passed:
            flags.append("format_failure")
        if groundedness is not None and groundedness < self.settings.grounding_threshold:
            flags.append("grounding_failure")
        if hallucination_risk >= self.settings.hallucination_high_risk_threshold:
            flags.append("hallucination_high_risk")

        passed = overall_score >= self.settings.pass_threshold and not {
            "format_failure",
            "grounding_failure",
            "hallucination_high_risk",
        }.intersection(flags)

        metric_details = {
            "weights": {name: weight for name, (_, weight) in weighted_scores.items()},
            "format_check": asdict(format_result),
            "groundedness_details": groundedness_details,
            "embedding_backend_status": self.similarity_backend.status,
            "latency_ms": round(latency_ms, 2),
            "prompt_tokens": prompt_tokens,
            "output_tokens": output_tokens,
            "pass_threshold": self.settings.pass_threshold,
        }

        return EvaluationResult(
            answer_relevance=answer_relevance,
            semantic_similarity=semantic_similarity,
            groundedness=groundedness,
            hallucination_risk=hallucination_risk,
            format_compliance=format_result.score,
            overall_score=overall_score,
            passed=passed,
            risk_bucket=risk_bucket,
            flags=flags,
            unsupported_claims=unsupported_claims,
            metric_details=metric_details,
        )
