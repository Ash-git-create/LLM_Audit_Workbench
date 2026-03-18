from __future__ import annotations

import json
from typing import Any


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True)


def from_json(value: str | None, default: Any) -> Any:
    if value in {None, ""}:
        return default
    return json.loads(value)
