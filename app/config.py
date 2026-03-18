from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_env: str
    database_path: Path
    default_model_id: str
    enable_embeddings: bool
    embedding_model_id: str
    model_device: str
    hf_local_files_only: bool
    default_temperature: float
    default_max_new_tokens: int
    pass_threshold: float
    grounding_threshold: float
    hallucination_high_risk_threshold: float
    root_dir: Path
    sample_data_dir: Path
    docs_dir: Path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    database_path = Path(os.getenv("DATABASE_PATH", "data/workbench.db"))
    if not database_path.is_absolute():
        database_path = ROOT_DIR / database_path

    return Settings(
        app_name=os.getenv("APP_NAME", "AI Governance & LLM Evaluation Workbench"),
        app_env=os.getenv("APP_ENV", "local"),
        database_path=database_path,
        default_model_id=os.getenv("DEFAULT_MODEL_ID", "google/flan-t5-base"),
        enable_embeddings=_as_bool(os.getenv("ENABLE_EMBEDDINGS"), True),
        embedding_model_id=os.getenv(
            "EMBEDDING_MODEL_ID",
            "sentence-transformers/all-MiniLM-L6-v2",
        ),
        model_device=os.getenv("MODEL_DEVICE", "cpu"),
        hf_local_files_only=_as_bool(os.getenv("HF_LOCAL_FILES_ONLY"), False),
        default_temperature=float(os.getenv("DEFAULT_TEMPERATURE", "0.2")),
        default_max_new_tokens=int(os.getenv("DEFAULT_MAX_NEW_TOKENS", "128")),
        pass_threshold=float(os.getenv("PASS_THRESHOLD", "0.72")),
        grounding_threshold=float(os.getenv("GROUNDING_THRESHOLD", "0.50")),
        hallucination_high_risk_threshold=float(
            os.getenv("HALLUCINATION_HIGH_RISK_THRESHOLD", "0.70")
        ),
        root_dir=ROOT_DIR,
        sample_data_dir=ROOT_DIR / "sample_data",
        docs_dir=ROOT_DIR / "docs",
    )
