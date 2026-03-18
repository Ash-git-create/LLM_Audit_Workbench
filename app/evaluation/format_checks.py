from __future__ import annotations

import json
import re

from app.models.entities import FormatCheckResult
from app.utils.text import normalize_text, word_count


def check_format(text: str, expected_format: str | None) -> FormatCheckResult:
    if not expected_format:
        return FormatCheckResult(
            score=1.0,
            passed=True,
            expected_format=None,
            details="No expected format provided.",
        )

    normalized_format = expected_format.strip()
    normalized_lower = normalized_format.lower()

    if normalized_lower == "short_answer":
        words = word_count(text)
        if words <= 60:
            return FormatCheckResult(1.0, True, normalized_format, f"Output has {words} words.")
        if words <= 90:
            return FormatCheckResult(0.5, False, normalized_format, f"Output has {words} words.")
        return FormatCheckResult(0.0, False, normalized_format, f"Output has {words} words.")

    if normalized_lower == "bullet_list":
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        bullet_lines = [
            line
            for line in lines
            if line.startswith(("-", "*")) or re.match(r"^\d+\.", line)
        ]
        if not lines:
            return FormatCheckResult(0.0, False, normalized_format, "Output is empty.")
        ratio = len(bullet_lines) / len(lines)
        passed = len(bullet_lines) >= 2 and ratio >= 0.8
        score = 1.0 if passed else round(ratio, 2)
        return FormatCheckResult(
            score=score,
            passed=passed,
            expected_format=normalized_format,
            details=f"{len(bullet_lines)} of {len(lines)} lines look like bullets.",
        )

    if normalized_lower == "json":
        try:
            parsed = json.loads(text)
            if isinstance(parsed, (dict, list)):
                return FormatCheckResult(1.0, True, normalized_format, "Valid JSON parsed successfully.")
            return FormatCheckResult(0.7, True, normalized_format, "JSON parsed but root type is unusual.")
        except json.JSONDecodeError as error:
            return FormatCheckResult(0.0, False, normalized_format, f"Invalid JSON: {error.msg}")

    if normalized_lower == "markdown_table":
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        has_header = any("|" in line for line in lines[:2])
        has_separator = any(re.search(r"\|?\s*:?-{3,}:?\s*\|", line) for line in lines)
        passed = has_header and has_separator
        return FormatCheckResult(
            score=1.0 if passed else 0.0,
            passed=passed,
            expected_format=normalized_format,
            details="Markdown table structure detected." if passed else "Expected pipes and separator row.",
        )

    if normalized_lower.startswith("contains:"):
        required = normalized_format.split(":", 1)[1].strip()
        passed = normalize_text(required) in normalize_text(text)
        return FormatCheckResult(
            score=1.0 if passed else 0.0,
            passed=passed,
            expected_format=normalized_format,
            details=f"Required substring: {required}",
        )

    if normalized_lower.startswith("regex:"):
        pattern = normalized_format.split(":", 1)[1].strip()
        passed = re.search(pattern, text) is not None
        return FormatCheckResult(
            score=1.0 if passed else 0.0,
            passed=passed,
            expected_format=normalized_format,
            details=f"Regex pattern: {pattern}",
        )

    return FormatCheckResult(
        score=1.0,
        passed=True,
        expected_format=normalized_format,
        details="Unknown format rule treated as informational only.",
    )
