from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import get_settings
from app.db import Database
from app.logging_config import configure_logging
from app.services.audit_service import AuditService
from app.services.bootstrap_service import BootstrapService
from app.services.dataset_manager import DatasetManager
from app.services.prompt_manager import PromptManager
from app.storage.repositories import AuditRepository, DatasetRepository, PromptRepository


def main() -> None:
    configure_logging()
    settings = get_settings()
    db = Database(settings.database_path)
    db.initialize()

    audit_service = AuditService(AuditRepository(db))
    prompt_manager = PromptManager(PromptRepository(db), audit_service)
    dataset_manager = DatasetManager(DatasetRepository(db), audit_service, settings)
    BootstrapService(prompt_manager, dataset_manager).ensure_sample_assets()

    print(f"Initialized database and sample assets at {settings.database_path}")


if __name__ == "__main__":
    main()
