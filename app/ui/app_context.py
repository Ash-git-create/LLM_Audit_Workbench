from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from app.config import Settings, get_settings
from app.db import Database
from app.evaluation.evaluator import EvaluationEngine
from app.logging_config import configure_logging
from app.providers.registry import ProviderRegistry
from app.services.audit_service import AuditService
from app.services.bootstrap_service import BootstrapService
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


@dataclass
class AppContext:
    settings: Settings
    prompt_manager: PromptManager
    dataset_manager: DatasetManager
    run_manager: RunManager
    review_manager: ReviewManager
    report_generator: ReportGenerator
    audit_service: AuditService


@st.cache_resource(show_spinner=False)
def get_app_context() -> AppContext:
    configure_logging()
    settings = get_settings()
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
    BootstrapService(prompt_manager, dataset_manager).ensure_sample_assets()

    evaluator = EvaluationEngine(settings)
    provider_registry = ProviderRegistry(settings)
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
    return AppContext(
        settings=settings,
        prompt_manager=prompt_manager,
        dataset_manager=dataset_manager,
        run_manager=run_manager,
        review_manager=review_manager,
        report_generator=report_generator,
        audit_service=audit_service,
    )
