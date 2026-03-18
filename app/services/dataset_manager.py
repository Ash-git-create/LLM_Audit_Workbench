from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from app.config import Settings
from app.services.audit_service import AuditService
from app.storage.repositories import DatasetRepository
from app.utils.serialization import from_json
from app.utils.time import utc_now_iso


DATASET_ALIASES = {
    "query": "input_query",
    "question": "input_query",
    "answer": "reference_answer",
    "gold_answer": "reference_answer",
    "context": "reference_context",
    "expected_output_format": "expected_format",
    "tag": "category",
}


class DatasetValidationError(ValueError):
    pass


class DatasetManager:
    def __init__(
        self,
        repository: DatasetRepository,
        audit_service: AuditService,
        settings: Settings,
    ) -> None:
        self.repository = repository
        self.audit_service = audit_service
        self.settings = settings

    def list_datasets(self) -> list[dict[str, Any]]:
        rows = self.repository.list_datasets()
        for row in rows:
            row["tags"] = from_json(row.pop("tags_json"), [])
        return rows

    def get_dataset_detail(self, dataset_id: int) -> dict[str, Any] | None:
        dataset = self.repository.get_dataset(dataset_id)
        if dataset is None:
            return None
        dataset["tags"] = from_json(dataset.pop("tags_json"), [])
        records = self.repository.get_records(dataset_id)
        for record in records:
            record["metadata"] = from_json(record.pop("metadata_json"), {})
        dataset["records"] = records
        return dataset

    def _normalize_row(self, row: dict[str, Any]) -> dict[str, Any]:
        normalized: dict[str, Any] = {}
        for key, value in row.items():
            canonical_key = DATASET_ALIASES.get(key.strip(), key.strip())
            normalized[canonical_key] = value
        return normalized

    def _validate_records(self, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not records:
            raise DatasetValidationError("Dataset is empty.")

        normalized_records: list[dict[str, Any]] = []
        for index, raw_record in enumerate(records, start=1):
            record = self._normalize_row(raw_record)
            input_query = str(record.get("input_query", "")).strip()
            reference_answer = str(record.get("reference_answer", "")).strip()
            reference_context = str(record.get("reference_context", "")).strip()
            if not input_query:
                raise DatasetValidationError(f"Row {index} is missing input_query.")
            if not reference_answer and not reference_context:
                raise DatasetValidationError(
                    f"Row {index} must include reference_answer or reference_context."
                )
            metadata = record.get("metadata", {})
            if isinstance(metadata, str) and metadata.strip():
                metadata = json.loads(metadata)
            if not isinstance(metadata, dict):
                metadata = {"raw_metadata": metadata}
            normalized_records.append(
                {
                    "input_query": input_query,
                    "reference_answer": reference_answer,
                    "reference_context": reference_context,
                    "expected_format": str(record.get("expected_format", "")).strip(),
                    "category": str(record.get("category", "")).strip(),
                    "metadata": metadata,
                }
            )
        return normalized_records

    def _load_csv_bytes(self, data: bytes) -> list[dict[str, Any]]:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8")))
        return [dict(row) for row in reader]

    def _load_json_bytes(self, data: bytes) -> list[dict[str, Any]]:
        payload = json.loads(data.decode("utf-8"))
        if isinstance(payload, dict):
            if "records" in payload and isinstance(payload["records"], list):
                return payload["records"]
            raise DatasetValidationError("JSON dataset must be a list or contain a records list.")
        if not isinstance(payload, list):
            raise DatasetValidationError("JSON dataset must be a list of objects.")
        return payload

    def import_dataset_bytes(
        self,
        *,
        name: str,
        description: str,
        source_filename: str,
        data: bytes,
        tags: str,
        actor: str = "system",
    ) -> int:
        suffix = Path(source_filename).suffix.lower()
        if suffix == ".csv":
            raw_records = self._load_csv_bytes(data)
        elif suffix == ".json":
            raw_records = self._load_json_bytes(data)
        else:
            raise DatasetValidationError("Only CSV and JSON datasets are supported.")

        records = self._validate_records(raw_records)
        dataset_id = self.repository.create_dataset(
            name=name.strip(),
            description=description.strip(),
            source_filename=source_filename,
            tags=[item.strip() for item in tags.split(",") if item.strip()],
            schema_notes="Required fields: input_query plus reference_answer or reference_context.",
            records=records,
            created_at=utc_now_iso(),
        )
        self.audit_service.log(
            entity_type="dataset",
            entity_id=dataset_id,
            action="imported",
            actor=actor,
            details={"name": name.strip(), "record_count": len(records)},
        )
        return dataset_id

    def ensure_sample_datasets(self) -> None:
        sample_files = [
            (
                "Factual QA - Grounded",
                "Grounded factual QA tasks with short-answer responses and source context.",
                self.settings.sample_data_dir / "factual_qa_context.csv",
                "factual,grounded,sample",
            ),
            (
                "Support Helpdesk - Policy Responses",
                "Internal helpdesk tasks with expected support style responses and policy snippets.",
                self.settings.sample_data_dir / "support_helpdesk_prompts.csv",
                "support,helpdesk,sample",
            ),
        ]
        for name, description, path, tags in sample_files:
            if not path.exists():
                continue
            if self.repository.get_dataset_by_name(name):
                continue
            self.import_dataset_bytes(
                name=name,
                description=description,
                source_filename=path.name,
                data=path.read_bytes(),
                tags=tags,
                actor="bootstrap",
            )
