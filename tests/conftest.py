from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import Settings
from app.db import Database
from app.evaluation.evaluator import EvaluationEngine
from app.models.entities import GenerationResponse, GenerationSettings
from app.services.audit_service import AuditService
from app.services.dataset_manager import DatasetManager
from app.services.prompt_manager import PromptManager
from app.services.report_generator import ReportGenerator
from app.services.review_manager import ReviewManager
from app.services.run_manager import RunManager
from app.storage.repositories import (
    AuditRepository,
    DatasetRepository,
    PromptRepository,
    ReviewRepository,
    RunRepository,
)


class FakeProvider:
    provider_name = "fake_provider"

    def __init__(self, responses: dict[str, str]) -> None:
        self.responses = responses
        self.model_id = "fake-local-model"

    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def generate(self, prompt: str, settings: GenerationSettings) -> GenerationResponse:
        response_text = "Insufficient support in the reference context."
        for marker, value in self.responses.items():
            if marker in prompt:
                response_text = value
                break
        return GenerationResponse(
            text=response_text,
            latency_ms=12.5,
            prompt_tokens=self.count_tokens(prompt),
            output_tokens=self.count_tokens(response_text),
            model_name=self.model_id,
            provider_name=self.provider_name,
            estimated_cost_usd=0.0,
        )


class FakeProviderRegistry:
    def __init__(self, responses: dict[str, str]) -> None:
        self.provider = FakeProvider(responses)

    def list_models(self) -> list[dict[str, str]]:
        return [
            {
                "provider_name": "fake_provider",
                "model_id": self.provider.model_id,
                "label": "Fake Local Model",
                "default": True,
                "recommended": True,
                "description": "Deterministic test double.",
            }
        ]

    def get_provider(self, model_id: str) -> FakeProvider:
        return self.provider


@pytest.fixture()
def service_bundle(tmp_path: Path):
    settings = Settings(
        app_name="Test Workbench",
        app_env="test",
        database_path=tmp_path / "test.db",
        default_model_id="fake-local-model",
        enable_embeddings=False,
        embedding_model_id="none",
        model_device="cpu",
        hf_local_files_only=True,
        default_temperature=0.0,
        default_max_new_tokens=64,
        pass_threshold=0.72,
        grounding_threshold=0.50,
        hallucination_high_risk_threshold=0.70,
        root_dir=tmp_path,
        sample_data_dir=tmp_path,
        docs_dir=tmp_path,
    )
    db = Database(settings.database_path)
    db.initialize()

    prompt_repository = PromptRepository(db)
    dataset_repository = DatasetRepository(db)
    run_repository = RunRepository(db)
    review_repository = ReviewRepository(db)
    audit_repository = AuditRepository(db)

    audit_service = AuditService(audit_repository)
    prompt_manager = PromptManager(prompt_repository, audit_service)
    dataset_manager = DatasetManager(dataset_repository, audit_service, settings)
    evaluator = EvaluationEngine(settings)
    provider_registry = FakeProviderRegistry(
        {
            "capital of France": "Paris",
            "temporary admin access": "- Open a privileged access request.\n- Include business justification and duration.\n- Wait for manager and security approval.",
        }
    )
    run_manager = RunManager(
        settings=settings,
        prompt_repository=prompt_repository,
        dataset_repository=dataset_repository,
        run_repository=run_repository,
        evaluator=evaluator,
        provider_registry=provider_registry,
        audit_service=audit_service,
    )
    review_manager = ReviewManager(
        run_repository=run_repository,
        review_repository=review_repository,
        audit_service=audit_service,
    )
    report_generator = ReportGenerator(
        settings=settings,
        run_manager=run_manager,
        audit_service=audit_service,
    )

    return {
        "settings": settings,
        "prompt_manager": prompt_manager,
        "dataset_manager": dataset_manager,
        "run_manager": run_manager,
        "review_manager": review_manager,
        "report_generator": report_generator,
        "audit_service": audit_service,
    }
