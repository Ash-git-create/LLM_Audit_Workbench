from __future__ import annotations

from typing import Any

from app.storage.repositories import AuditRepository
from app.utils.serialization import from_json
from app.utils.time import utc_now_iso


class AuditService:
    def __init__(self, repository: AuditRepository) -> None:
        self.repository = repository

    def log(
        self,
        *,
        entity_type: str,
        entity_id: int | None,
        action: str,
        actor: str = "system",
        details: dict[str, Any] | None = None,
    ) -> int:
        return self.repository.log_action(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor=actor,
            details=details or {},
            created_at=utc_now_iso(),
        )

    def list_logs(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.repository.list_logs(limit=limit)
        for row in rows:
            row["details"] = from_json(row.pop("details_json"), {})
        return rows
