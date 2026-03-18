from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.db import Database
from app.utils.serialization import to_json


class PromptRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_templates(self) -> list[dict[str, Any]]:
        query = """
        SELECT
            t.*,
            pv.id AS active_version_id,
            pv.version_number AS active_version_number,
            pv.template_body AS active_template_body,
            pv.input_variables_json AS active_input_variables_json,
            (
                SELECT COUNT(*)
                FROM prompt_versions versions
                WHERE versions.template_id = t.id
            ) AS version_count
        FROM prompt_templates t
        LEFT JOIN prompt_versions pv
            ON pv.template_id = t.id AND pv.is_active = 1
        ORDER BY t.updated_at DESC, t.name ASC
        """
        return self.db.fetch_all(query)

    def get_template(self, template_id: int) -> dict[str, Any] | None:
        return self.db.fetch_one(
            "SELECT * FROM prompt_templates WHERE id = ?",
            (template_id,),
        )

    def get_prompt_version(self, version_id: int) -> dict[str, Any] | None:
        query = """
        SELECT pv.*, t.name AS template_name, t.description, t.use_case, t.tags_json
        FROM prompt_versions pv
        JOIN prompt_templates t ON t.id = pv.template_id
        WHERE pv.id = ?
        """
        return self.db.fetch_one(query, (version_id,))

    def get_versions(self, template_id: int) -> list[dict[str, Any]]:
        query = """
        SELECT *
        FROM prompt_versions
        WHERE template_id = ?
        ORDER BY version_number DESC
        """
        return self.db.fetch_all(query, (template_id,))

    def create_template(
        self,
        *,
        name: str,
        description: str,
        use_case: str,
        tags: list[str],
        template_body: str,
        input_variables: list[str],
        change_notes: str,
        created_at: str,
    ) -> tuple[int, int]:
        with self.db.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO prompt_templates (
                    name,
                    description,
                    use_case,
                    tags_json,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    description,
                    use_case,
                    to_json(tags),
                    created_at,
                    created_at,
                ),
            )
            template_id = int(cursor.lastrowid)
            version_cursor = connection.execute(
                """
                INSERT INTO prompt_versions (
                    template_id,
                    version_number,
                    template_body,
                    input_variables_json,
                    change_notes,
                    is_active,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    template_id,
                    1,
                    template_body,
                    to_json(input_variables),
                    change_notes,
                    1,
                    created_at,
                ),
            )
            return template_id, int(version_cursor.lastrowid)

    def add_version(
        self,
        *,
        template_id: int,
        template_body: str,
        input_variables: list[str],
        change_notes: str,
        created_at: str,
    ) -> tuple[int, int]:
        with self.db.connect() as connection:
            row = connection.execute(
                """
                SELECT COALESCE(MAX(version_number), 0) AS version_number
                FROM prompt_versions
                WHERE template_id = ?
                """,
                (template_id,),
            ).fetchone()
            next_version = int(row["version_number"]) + 1
            connection.execute(
                "UPDATE prompt_versions SET is_active = 0 WHERE template_id = ?",
                (template_id,),
            )
            cursor = connection.execute(
                """
                INSERT INTO prompt_versions (
                    template_id,
                    version_number,
                    template_body,
                    input_variables_json,
                    change_notes,
                    is_active,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    template_id,
                    next_version,
                    template_body,
                    to_json(input_variables),
                    change_notes,
                    1,
                    created_at,
                ),
            )
            connection.execute(
                "UPDATE prompt_templates SET updated_at = ? WHERE id = ?",
                (created_at, template_id),
            )
            return int(cursor.lastrowid), next_version

    def update_template_metadata(
        self,
        *,
        template_id: int,
        description: str,
        use_case: str,
        tags: list[str],
        updated_at: str,
    ) -> None:
        self.db.execute(
            """
            UPDATE prompt_templates
            SET description = ?, use_case = ?, tags_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (description, use_case, to_json(tags), updated_at, template_id),
        )


class DatasetRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_datasets(self) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT *
            FROM datasets
            ORDER BY created_at DESC, name ASC
            """
        )

    def get_dataset(self, dataset_id: int) -> dict[str, Any] | None:
        return self.db.fetch_one(
            "SELECT * FROM datasets WHERE id = ?",
            (dataset_id,),
        )

    def get_dataset_by_name(self, name: str) -> dict[str, Any] | None:
        return self.db.fetch_one(
            "SELECT * FROM datasets WHERE name = ?",
            (name,),
        )

    def get_records(self, dataset_id: int, *, limit: int | None = None) -> list[dict[str, Any]]:
        query = """
        SELECT *
        FROM dataset_records
        WHERE dataset_id = ?
        ORDER BY row_index ASC
        """
        params: tuple[Any, ...] = (dataset_id,)
        if limit is not None:
            query += " LIMIT ?"
            params = (dataset_id, limit)
        return self.db.fetch_all(query, params)

    def create_dataset(
        self,
        *,
        name: str,
        description: str,
        source_filename: str,
        tags: list[str],
        schema_notes: str,
        records: Iterable[dict[str, Any]],
        created_at: str,
    ) -> int:
        materialized_records = list(records)
        with self.db.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO datasets (
                    name,
                    description,
                    source_filename,
                    tags_json,
                    schema_notes,
                    record_count,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    description,
                    source_filename,
                    to_json(tags),
                    schema_notes,
                    len(materialized_records),
                    created_at,
                ),
            )
            dataset_id = int(cursor.lastrowid)
            connection.executemany(
                """
                INSERT INTO dataset_records (
                    dataset_id,
                    row_index,
                    input_query,
                    reference_answer,
                    reference_context,
                    expected_format,
                    category,
                    metadata_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        dataset_id,
                        index,
                        record["input_query"],
                        record.get("reference_answer", ""),
                        record.get("reference_context", ""),
                        record.get("expected_format", ""),
                        record.get("category", ""),
                        to_json(record.get("metadata", {})),
                    )
                    for index, record in enumerate(materialized_records, start=1)
                ],
            )
            return dataset_id


class RunRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create_run(self, **payload: Any) -> int:
        return self.db.execute(
            """
            INSERT INTO evaluation_runs (
                run_name,
                run_type,
                prompt_template_id,
                prompt_version_id,
                dataset_id,
                provider_name,
                model_name,
                embedding_model_name,
                temperature,
                max_new_tokens,
                status,
                initiated_by,
                started_at,
                notes,
                metadata_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["run_name"],
                payload["run_type"],
                payload["prompt_template_id"],
                payload["prompt_version_id"],
                payload.get("dataset_id"),
                payload["provider_name"],
                payload["model_name"],
                payload.get("embedding_model_name"),
                payload["temperature"],
                payload["max_new_tokens"],
                payload["status"],
                payload.get("initiated_by"),
                payload["started_at"],
                payload.get("notes", ""),
                to_json(payload.get("metadata", {})),
            ),
        )

    def add_result(self, **payload: Any) -> int:
        return self.db.execute(
            """
            INSERT INTO run_results (
                run_id,
                dataset_record_id,
                input_query,
                rendered_prompt,
                model_output,
                reference_answer,
                reference_context,
                expected_format,
                category,
                latency_ms,
                prompt_tokens,
                output_tokens,
                estimated_cost_usd,
                answer_relevance,
                semantic_similarity,
                groundedness,
                hallucination_risk,
                format_compliance,
                overall_score,
                passed,
                risk_bucket,
                flags_json,
                unsupported_claims_json,
                metric_details_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["run_id"],
                payload.get("dataset_record_id"),
                payload["input_query"],
                payload["rendered_prompt"],
                payload["model_output"],
                payload.get("reference_answer", ""),
                payload.get("reference_context", ""),
                payload.get("expected_format", ""),
                payload.get("category", ""),
                payload["latency_ms"],
                payload["prompt_tokens"],
                payload["output_tokens"],
                payload["estimated_cost_usd"],
                payload["answer_relevance"],
                payload.get("semantic_similarity"),
                payload.get("groundedness"),
                payload["hallucination_risk"],
                payload["format_compliance"],
                payload["overall_score"],
                int(payload["passed"]),
                payload["risk_bucket"],
                to_json(payload.get("flags", [])),
                to_json(payload.get("unsupported_claims", [])),
                to_json(payload.get("metric_details", {})),
                payload["created_at"],
            ),
        )

    def complete_run(
        self,
        *,
        run_id: int,
        status: str,
        completed_at: str,
        pass_rate: float,
        average_overall_score: float,
        average_latency_ms: float,
        average_hallucination_risk: float,
        total_prompt_tokens: int,
        total_output_tokens: int,
        estimated_cost_usd: float,
    ) -> None:
        self.db.execute(
            """
            UPDATE evaluation_runs
            SET
                status = ?,
                completed_at = ?,
                pass_rate = ?,
                average_overall_score = ?,
                average_latency_ms = ?,
                average_hallucination_risk = ?,
                total_prompt_tokens = ?,
                total_output_tokens = ?,
                estimated_cost_usd = ?
            WHERE id = ?
            """,
            (
                status,
                completed_at,
                pass_rate,
                average_overall_score,
                average_latency_ms,
                average_hallucination_risk,
                total_prompt_tokens,
                total_output_tokens,
                estimated_cost_usd,
                run_id,
            ),
        )

    def fail_run(self, *, run_id: int, completed_at: str, notes: str) -> None:
        self.db.execute(
            """
            UPDATE evaluation_runs
            SET status = 'failed', completed_at = ?, notes = ?
            WHERE id = ?
            """,
            (completed_at, notes, run_id),
        )

    def list_runs(
        self,
        *,
        model_name: str | None = None,
        dataset_id: int | None = None,
        prompt_template_id: int | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        query = """
        SELECT
            runs.*,
            templates.name AS prompt_template_name,
            versions.version_number,
            datasets.name AS dataset_name
        FROM evaluation_runs runs
        JOIN prompt_templates templates ON templates.id = runs.prompt_template_id
        JOIN prompt_versions versions ON versions.id = runs.prompt_version_id
        LEFT JOIN datasets ON datasets.id = runs.dataset_id
        WHERE 1 = 1
        """
        params: list[Any] = []
        if model_name:
            query += " AND runs.model_name = ?"
            params.append(model_name)
        if dataset_id:
            query += " AND runs.dataset_id = ?"
            params.append(dataset_id)
        if prompt_template_id:
            query += " AND runs.prompt_template_id = ?"
            params.append(prompt_template_id)
        if status:
            query += " AND runs.status = ?"
            params.append(status)
        query += " ORDER BY runs.started_at DESC"
        return self.db.fetch_all(query, tuple(params))

    def get_run(self, run_id: int) -> dict[str, Any] | None:
        query = """
        SELECT
            runs.*,
            templates.name AS prompt_template_name,
            versions.version_number,
            versions.template_body,
            datasets.name AS dataset_name
        FROM evaluation_runs runs
        JOIN prompt_templates templates ON templates.id = runs.prompt_template_id
        JOIN prompt_versions versions ON versions.id = runs.prompt_version_id
        LEFT JOIN datasets ON datasets.id = runs.dataset_id
        WHERE runs.id = ?
        """
        return self.db.fetch_one(query, (run_id,))

    def list_results(
        self,
        *,
        run_id: int | None = None,
        flagged_only: bool = False,
        reviewed_only: bool = False,
        unreviewed_only: bool = False,
        model_name: str | None = None,
        dataset_id: int | None = None,
        prompt_template_id: int | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        query = """
        SELECT
            results.*,
            runs.run_name,
            runs.run_type,
            runs.model_name,
            runs.dataset_id,
            runs.status AS run_status,
            templates.name AS prompt_template_name,
            versions.version_number,
            datasets.name AS dataset_name,
            reviews.id AS review_id,
            reviews.reviewer_name,
            reviews.verdict AS review_verdict,
            reviews.override_pass,
            reviews.notes AS review_notes,
            reviews.updated_at AS review_updated_at
        FROM run_results results
        JOIN evaluation_runs runs ON runs.id = results.run_id
        JOIN prompt_templates templates ON templates.id = runs.prompt_template_id
        JOIN prompt_versions versions ON versions.id = runs.prompt_version_id
        LEFT JOIN datasets ON datasets.id = runs.dataset_id
        LEFT JOIN human_reviews reviews ON reviews.run_result_id = results.id
        WHERE 1 = 1
        """
        params: list[Any] = []
        if run_id is not None:
            query += " AND results.run_id = ?"
            params.append(run_id)
        if flagged_only:
            query += " AND (results.passed = 0 OR results.risk_bucket = 'high' OR results.flags_json <> '[]')"
        if reviewed_only:
            query += " AND reviews.id IS NOT NULL"
        if unreviewed_only:
            query += " AND reviews.id IS NULL"
        if model_name:
            query += " AND runs.model_name = ?"
            params.append(model_name)
        if dataset_id:
            query += " AND runs.dataset_id = ?"
            params.append(dataset_id)
        if prompt_template_id:
            query += " AND runs.prompt_template_id = ?"
            params.append(prompt_template_id)
        query += " ORDER BY results.created_at DESC"
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        return self.db.fetch_all(query, tuple(params))

    def get_result(self, result_id: int) -> dict[str, Any] | None:
        rows = self.list_results(limit=1)
        for row in rows:
            if row["id"] == result_id:
                return row
        query = """
        SELECT
            results.*,
            runs.run_name,
            runs.run_type,
            runs.model_name,
            runs.dataset_id,
            templates.name AS prompt_template_name,
            versions.version_number,
            datasets.name AS dataset_name,
            reviews.id AS review_id,
            reviews.reviewer_name,
            reviews.verdict AS review_verdict,
            reviews.override_pass,
            reviews.notes AS review_notes,
            reviews.updated_at AS review_updated_at
        FROM run_results results
        JOIN evaluation_runs runs ON runs.id = results.run_id
        JOIN prompt_templates templates ON templates.id = runs.prompt_template_id
        JOIN prompt_versions versions ON versions.id = runs.prompt_version_id
        LEFT JOIN datasets ON datasets.id = runs.dataset_id
        LEFT JOIN human_reviews reviews ON reviews.run_result_id = results.id
        WHERE results.id = ?
        """
        return self.db.fetch_one(query, (result_id,))


class ReviewRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def upsert_review(
        self,
        *,
        run_result_id: int,
        reviewer_name: str,
        verdict: str,
        override_pass: bool | None,
        notes: str,
        created_at: str,
    ) -> None:
        with self.db.connect() as connection:
            existing = connection.execute(
                "SELECT id FROM human_reviews WHERE run_result_id = ?",
                (run_result_id,),
            ).fetchone()
            if existing:
                connection.execute(
                    """
                    UPDATE human_reviews
                    SET reviewer_name = ?, verdict = ?, override_pass = ?, notes = ?, updated_at = ?
                    WHERE run_result_id = ?
                    """,
                    (
                        reviewer_name,
                        verdict,
                        None if override_pass is None else int(override_pass),
                        notes,
                        created_at,
                        run_result_id,
                    ),
                )
                return

            connection.execute(
                """
                INSERT INTO human_reviews (
                    run_result_id,
                    reviewer_name,
                    verdict,
                    override_pass,
                    notes,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_result_id,
                    reviewer_name,
                    verdict,
                    None if override_pass is None else int(override_pass),
                    notes,
                    created_at,
                    created_at,
                ),
            )

    def get_review(self, run_result_id: int) -> dict[str, Any] | None:
        return self.db.fetch_one(
            "SELECT * FROM human_reviews WHERE run_result_id = ?",
            (run_result_id,),
        )


class AuditRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def log_action(
        self,
        *,
        entity_type: str,
        entity_id: int | None,
        action: str,
        actor: str,
        details: dict[str, Any],
        created_at: str,
    ) -> int:
        return self.db.execute(
            """
            INSERT INTO audit_logs (
                entity_type,
                entity_id,
                action,
                actor,
                details_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                entity_type,
                entity_id,
                action,
                actor,
                to_json(details),
                created_at,
            ),
        )

    def list_logs(self, *, limit: int = 100) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            """
            SELECT *
            FROM audit_logs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
