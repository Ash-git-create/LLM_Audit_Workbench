from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


JsonDict = dict[str, Any]


@dataclass(slots=True)
class GenerationSettings:
    temperature: float
    max_new_tokens: int


@dataclass(slots=True)
class GenerationResponse:
    text: str
    latency_ms: float
    prompt_tokens: int
    output_tokens: int
    model_name: str
    provider_name: str
    estimated_cost_usd: float = 0.0


@dataclass(slots=True)
class FormatCheckResult:
    score: float
    passed: bool
    expected_format: str | None
    details: str


@dataclass(slots=True)
class EvaluationResult:
    answer_relevance: float
    semantic_similarity: float | None
    groundedness: float | None
    hallucination_risk: float
    format_compliance: float
    overall_score: float
    passed: bool
    risk_bucket: str
    flags: list[str] = field(default_factory=list)
    unsupported_claims: list[JsonDict] = field(default_factory=list)
    metric_details: JsonDict = field(default_factory=dict)


@dataclass(slots=True)
class ModelDescriptor:
    provider_name: str
    model_id: str
    label: str
    default: bool = False
    recommended: bool = False
    description: str = ""
