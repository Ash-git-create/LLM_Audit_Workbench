from __future__ import annotations

from typing import Any

from app.services.audit_service import AuditService
from app.storage.repositories import ReviewRepository, RunRepository
from app.utils.time import utc_now_iso


class ReviewManager:
    def __init__(
        self,
        *,
        run_repository: RunRepository,
        review_repository: ReviewRepository,
        audit_service: AuditService,
    ) -> None:
        self.run_repository = run_repository
        self.review_repository = review_repository
        self.audit_service = audit_service

    def list_review_queue(
        self,
        *,
        flagged_only: bool = True,
        reviewed_only: bool = False,
        unreviewed_only: bool = False,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        return self.run_repository.list_results(
            flagged_only=flagged_only,
            reviewed_only=reviewed_only,
            unreviewed_only=unreviewed_only,
            limit=limit,
        )

    def save_review(
        self,
        *,
        run_result_id: int,
        reviewer_name: str,
        verdict: str,
        override_pass: bool | None,
        notes: str,
    ) -> None:
        timestamp = utc_now_iso()
        self.review_repository.upsert_review(
            run_result_id=run_result_id,
            reviewer_name=reviewer_name.strip(),
            verdict=verdict,
            override_pass=override_pass,
            notes=notes.strip(),
            created_at=timestamp,
        )
        self.audit_service.log(
            entity_type="human_review",
            entity_id=run_result_id,
            action="saved",
            actor=reviewer_name.strip() or "reviewer",
            details={"verdict": verdict, "override_pass": override_pass},
        )
