from __future__ import annotations

from pathlib import Path

from app.config import Settings
from app.evaluation.evaluator import EvaluationEngine


def test_evaluator_flags_grounding_failures() -> None:
    settings = Settings(
        app_name="Test",
        app_env="test",
        database_path=Path("test.db"),
        default_model_id="fake-model",
        enable_embeddings=False,
        embedding_model_id="none",
        model_device="cpu",
        hf_local_files_only=True,
        default_temperature=0.0,
        default_max_new_tokens=64,
        pass_threshold=0.72,
        grounding_threshold=0.50,
        hallucination_high_risk_threshold=0.70,
        root_dir=Path("."),
        sample_data_dir=Path("."),
        docs_dir=Path("."),
    )
    evaluator = EvaluationEngine(settings)
    result = evaluator.evaluate(
        input_query="What is the capital of France?",
        model_output="Paris and Lyon are both capital cities of France.",
        reference_answer="Paris",
        reference_context="France's capital city is Paris.",
        expected_format="short_answer",
        latency_ms=5.0,
        prompt_tokens=10,
        output_tokens=12,
    )

    assert result.groundedness is not None
    assert result.groundedness < 0.50
    assert "grounding_failure" in result.flags
    assert result.risk_bucket in {"medium", "high"}
