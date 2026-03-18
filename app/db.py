from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS prompt_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        use_case TEXT,
        tags_json TEXT NOT NULL DEFAULT '[]',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS prompt_versions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template_id INTEGER NOT NULL,
        version_number INTEGER NOT NULL,
        template_body TEXT NOT NULL,
        input_variables_json TEXT NOT NULL DEFAULT '[]',
        change_notes TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL,
        FOREIGN KEY(template_id) REFERENCES prompt_templates(id),
        UNIQUE(template_id, version_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS datasets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        source_filename TEXT,
        tags_json TEXT NOT NULL DEFAULT '[]',
        schema_notes TEXT,
        record_count INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS dataset_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        dataset_id INTEGER NOT NULL,
        row_index INTEGER NOT NULL,
        input_query TEXT NOT NULL,
        reference_answer TEXT,
        reference_context TEXT,
        expected_format TEXT,
        category TEXT,
        metadata_json TEXT NOT NULL DEFAULT '{}',
        FOREIGN KEY(dataset_id) REFERENCES datasets(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS evaluation_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_name TEXT NOT NULL,
        run_type TEXT NOT NULL,
        prompt_template_id INTEGER NOT NULL,
        prompt_version_id INTEGER NOT NULL,
        dataset_id INTEGER,
        provider_name TEXT NOT NULL,
        model_name TEXT NOT NULL,
        embedding_model_name TEXT,
        temperature REAL NOT NULL,
        max_new_tokens INTEGER NOT NULL,
        status TEXT NOT NULL,
        initiated_by TEXT,
        pass_rate REAL NOT NULL DEFAULT 0,
        average_overall_score REAL NOT NULL DEFAULT 0,
        average_latency_ms REAL NOT NULL DEFAULT 0,
        average_hallucination_risk REAL NOT NULL DEFAULT 0,
        total_prompt_tokens INTEGER NOT NULL DEFAULT 0,
        total_output_tokens INTEGER NOT NULL DEFAULT 0,
        estimated_cost_usd REAL NOT NULL DEFAULT 0,
        started_at TEXT NOT NULL,
        completed_at TEXT,
        notes TEXT,
        metadata_json TEXT NOT NULL DEFAULT '{}',
        FOREIGN KEY(prompt_template_id) REFERENCES prompt_templates(id),
        FOREIGN KEY(prompt_version_id) REFERENCES prompt_versions(id),
        FOREIGN KEY(dataset_id) REFERENCES datasets(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS run_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER NOT NULL,
        dataset_record_id INTEGER,
        input_query TEXT NOT NULL,
        rendered_prompt TEXT NOT NULL,
        model_output TEXT NOT NULL,
        reference_answer TEXT,
        reference_context TEXT,
        expected_format TEXT,
        category TEXT,
        latency_ms REAL NOT NULL,
        prompt_tokens INTEGER NOT NULL DEFAULT 0,
        output_tokens INTEGER NOT NULL DEFAULT 0,
        estimated_cost_usd REAL NOT NULL DEFAULT 0,
        answer_relevance REAL NOT NULL,
        semantic_similarity REAL,
        groundedness REAL,
        hallucination_risk REAL NOT NULL,
        format_compliance REAL NOT NULL,
        overall_score REAL NOT NULL,
        passed INTEGER NOT NULL,
        risk_bucket TEXT NOT NULL,
        flags_json TEXT NOT NULL DEFAULT '[]',
        unsupported_claims_json TEXT NOT NULL DEFAULT '[]',
        metric_details_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        FOREIGN KEY(run_id) REFERENCES evaluation_runs(id),
        FOREIGN KEY(dataset_record_id) REFERENCES dataset_records(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS human_reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_result_id INTEGER NOT NULL UNIQUE,
        reviewer_name TEXT NOT NULL,
        verdict TEXT NOT NULL,
        override_pass INTEGER,
        notes TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(run_result_id) REFERENCES run_results(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_type TEXT NOT NULL,
        entity_id INTEGER,
        action TEXT NOT NULL,
        actor TEXT,
        details_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
    )
    """,
]


class Database:
    def __init__(self, database_path: Path) -> None:
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as connection:
            for statement in SCHEMA_STATEMENTS:
                connection.execute(statement)

    def fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    def fetch_one(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self.connect() as connection:
            row = connection.execute(query, params).fetchone()
        return dict(row) if row else None

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> int:
        with self.connect() as connection:
            cursor = connection.execute(query, params)
            return int(cursor.lastrowid)

    def execute_many(self, query: str, rows: list[tuple[Any, ...]]) -> None:
        with self.connect() as connection:
            connection.executemany(query, rows)
