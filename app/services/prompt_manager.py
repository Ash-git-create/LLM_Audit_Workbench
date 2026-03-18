from __future__ import annotations

from typing import Any

from app.services.audit_service import AuditService
from app.storage.repositories import PromptRepository
from app.utils.serialization import from_json
from app.utils.time import utc_now_iso


def _split_csv_items(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class PromptManager:
    def __init__(self, repository: PromptRepository, audit_service: AuditService) -> None:
        self.repository = repository
        self.audit_service = audit_service

    def list_templates(self) -> list[dict[str, Any]]:
        rows = self.repository.list_templates()
        for row in rows:
            row["tags"] = from_json(row.pop("tags_json"), [])
            row["active_input_variables"] = from_json(row.pop("active_input_variables_json"), [])
        return rows

    def get_template_detail(self, template_id: int) -> dict[str, Any] | None:
        template = self.repository.get_template(template_id)
        if template is None:
            return None
        template["tags"] = from_json(template.pop("tags_json"), [])
        versions = self.repository.get_versions(template_id)
        for version in versions:
            version["input_variables"] = from_json(version.pop("input_variables_json"), [])
        template["versions"] = versions
        return template

    def get_prompt_version(self, version_id: int) -> dict[str, Any] | None:
        version = self.repository.get_prompt_version(version_id)
        if version is None:
            return None
        version["tags"] = from_json(version.pop("tags_json"), [])
        version["input_variables"] = from_json(version.pop("input_variables_json"), [])
        return version

    def create_template(
        self,
        *,
        name: str,
        description: str,
        use_case: str,
        tags: str,
        template_body: str,
        input_variables: str,
        change_notes: str,
        actor: str = "system",
    ) -> tuple[int, int]:
        created_at = utc_now_iso()
        template_id, version_id = self.repository.create_template(
            name=name.strip(),
            description=description.strip(),
            use_case=use_case.strip(),
            tags=_split_csv_items(tags),
            template_body=template_body.strip(),
            input_variables=_split_csv_items(input_variables),
            change_notes=change_notes.strip(),
            created_at=created_at,
        )
        self.audit_service.log(
            entity_type="prompt_template",
            entity_id=template_id,
            action="created",
            actor=actor,
            details={"version_id": version_id, "name": name.strip()},
        )
        return template_id, version_id

    def add_version(
        self,
        *,
        template_id: int,
        template_body: str,
        input_variables: str,
        change_notes: str,
        actor: str = "system",
    ) -> tuple[int, int]:
        created_at = utc_now_iso()
        version_id, version_number = self.repository.add_version(
            template_id=template_id,
            template_body=template_body.strip(),
            input_variables=_split_csv_items(input_variables),
            change_notes=change_notes.strip(),
            created_at=created_at,
        )
        self.audit_service.log(
            entity_type="prompt_version",
            entity_id=version_id,
            action="created",
            actor=actor,
            details={"template_id": template_id, "version_number": version_number},
        )
        return version_id, version_number

    def update_template_metadata(
        self,
        *,
        template_id: int,
        description: str,
        use_case: str,
        tags: str,
        actor: str = "system",
    ) -> None:
        self.repository.update_template_metadata(
            template_id=template_id,
            description=description.strip(),
            use_case=use_case.strip(),
            tags=_split_csv_items(tags),
            updated_at=utc_now_iso(),
        )
        self.audit_service.log(
            entity_type="prompt_template",
            entity_id=template_id,
            action="metadata_updated",
            actor=actor,
            details={"use_case": use_case.strip()},
        )
