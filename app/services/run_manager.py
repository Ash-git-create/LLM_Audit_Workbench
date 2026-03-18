from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import asdict, is_dataclass
from statistics import mean
from typing import Any

from app.config import Settings
from app.evaluation.evaluator import EvaluationEngine
from app.models.entities import EvaluationResult, GenerationSettings
from app.providers.registry import ProviderRegistry
from app.services.audit_service import AuditService
from app.storage.repositories import DatasetRepository, PromptRepository, RunRepository
from app.utils.serialization import from_json
from app.utils.time import utc_now_iso


class SafeFormatDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


class RunManager:
    def __init__(
        self,
        *,
        settings: Settings,
        prompt_repository: PromptRepository,
        dataset_repository: DatasetRepository,
        run_repository: RunRepository,
        evaluator: EvaluationEngine,
        provider_registry: ProviderRegistry,
        audit_service: AuditService,
    ) -> None:
        self.settings = settings
        self.prompt_repository = prompt_repository
        self.dataset_repository = dataset_repository
        self.run_repository = run_repository
        self.evaluator = evaluator
        self.provider_registry = provider_registry
        self.audit_service = audit_service

    def list_models(self) -> list[dict[str, Any]]:
        models: list[dict[str, Any]] = []
        for descriptor in self.provider_registry.list_models():
            if isinstance(descriptor, dict):
                models.append(dict(descriptor))
                continue
            if is_dataclass(descriptor):
                models.append(asdict(descriptor))
                continue
            models.append(
                {
                    "provider_name": getattr(descriptor, "provider_name", ""),
                    "model_id": getattr(descriptor, "model_id", ""),
                    "label": getattr(descriptor, "label", ""),
                    "default": bool(getattr(descriptor, "default", False)),
                    "recommended": bool(getattr(descriptor, "recommended", False)),
                    "description": getattr(descriptor, "description", ""),
                }
            )
        return models

    def _hydrate_run(self, row: dict[str, Any]) -> dict[str, Any]:
        hydrated = dict(row)
        hydrated["metadata"] = from_json(hydrated.pop("metadata_json"), {})
        return hydrated

    def _hydrate_result(self, row: dict[str, Any]) -> dict[str, Any]:
        hydrated = dict(row)
        hydrated["flags"] = from_json(hydrated.pop("flags_json"), [])
        hydrated["unsupported_claims"] = from_json(hydrated.pop("unsupported_claims_json"), [])
        hydrated["metric_details"] = from_json(hydrated.pop("metric_details_json"), {})
        override_pass = hydrated.get("override_pass")
        hydrated["passed"] = bool(hydrated["passed"])
        hydrated["override_pass"] = None if override_pass is None else bool(override_pass)
        hydrated["effective_pass"] = (
            hydrated["override_pass"] if hydrated["override_pass"] is not None else hydrated["passed"]
        )
        return hydrated

    def list_runs(self, **filters: Any) -> list[dict[str, Any]]:
        return [self._hydrate_run(row) for row in self.run_repository.list_runs(**filters)]

    def list_results(self, **filters: Any) -> list[dict[str, Any]]:
        return [self._hydrate_result(row) for row in self.run_repository.list_results(**filters)]

    def get_run_detail(self, run_id: int) -> dict[str, Any] | None:
        run = self.run_repository.get_run(run_id)
        if run is None:
            return None
        hydrated_run = self._hydrate_run(run)
        hydrated_run["results"] = self.list_results(run_id=run_id)
        return hydrated_run

    def render_prompt(self, template_body: str, context: dict[str, Any]) -> str:
        normalized_context = {
            key: "" if value is None else value
            for key, value in context.items()
        }
        return template_body.format_map(SafeFormatDict(normalized_context))

    def _create_run(
        self,
        *,
        run_name: str,
        run_type: str,
        prompt_version: dict[str, Any],
        dataset_id: int | None,
        model_name: str,
        settings: GenerationSettings,
        initiated_by: str,
        notes: str,
        metadata: dict[str, Any],
    ) -> int:
        return self.run_repository.create_run(
            run_name=run_name,
            run_type=run_type,
            prompt_template_id=prompt_version["template_id"],
            prompt_version_id=prompt_version["id"],
            dataset_id=dataset_id,
            provider_name="huggingface_local",
            model_name=model_name,
            embedding_model_name=self.settings.embedding_model_id if self.settings.enable_embeddings else "",
            temperature=settings.temperature,
            max_new_tokens=settings.max_new_tokens,
            status="running",
            initiated_by=initiated_by,
            started_at=utc_now_iso(),
            notes=notes,
            metadata=metadata,
        )

    def _persist_result(
        self,
        *,
        run_id: int,
        dataset_record_id: int | None,
        context: dict[str, Any],
        rendered_prompt: str,
        generation,
        evaluation: EvaluationResult,
    ) -> int:
        return self.run_repository.add_result(
            run_id=run_id,
            dataset_record_id=dataset_record_id,
            input_query=context.get("input_query", ""),
            rendered_prompt=rendered_prompt,
            model_output=generation.text,
            reference_answer=context.get("reference_answer", ""),
            reference_context=context.get("reference_context", ""),
            expected_format=context.get("expected_format", ""),
            category=context.get("category", ""),
            latency_ms=generation.latency_ms,
            prompt_tokens=generation.prompt_tokens,
            output_tokens=generation.output_tokens,
            estimated_cost_usd=generation.estimated_cost_usd,
            answer_relevance=evaluation.answer_relevance,
            semantic_similarity=evaluation.semantic_similarity,
            groundedness=evaluation.groundedness,
            hallucination_risk=evaluation.hallucination_risk,
            format_compliance=evaluation.format_compliance,
            overall_score=evaluation.overall_score,
            passed=evaluation.passed,
            risk_bucket=evaluation.risk_bucket,
            flags=evaluation.flags,
            unsupported_claims=evaluation.unsupported_claims,
            metric_details=evaluation.metric_details,
            created_at=utc_now_iso(),
        )

    def _finalize_run(self, run_id: int) -> dict[str, Any]:
        results = self.list_results(run_id=run_id)
        if not results:
            aggregates = {
                "pass_rate": 0.0,
                "average_overall_score": 0.0,
                "average_latency_ms": 0.0,
                "average_hallucination_risk": 0.0,
                "total_prompt_tokens": 0,
                "total_output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        else:
            aggregates = {
                "pass_rate": round(mean(1.0 if row["passed"] else 0.0 for row in results), 4),
                "average_overall_score": round(mean(row["overall_score"] for row in results), 4),
                "average_latency_ms": round(mean(row["latency_ms"] for row in results), 2),
                "average_hallucination_risk": round(
                    mean(row["hallucination_risk"] for row in results), 4
                ),
                "total_prompt_tokens": sum(row["prompt_tokens"] for row in results),
                "total_output_tokens": sum(row["output_tokens"] for row in results),
                "estimated_cost_usd": round(sum(row["estimated_cost_usd"] for row in results), 4),
            }

        self.run_repository.complete_run(
            run_id=run_id,
            status="completed",
            completed_at=utc_now_iso(),
            **aggregates,
        )
        return self.get_run_detail(run_id) or {}

    def execute_single_run(
        self,
        *,
        run_name: str,
        prompt_version_id: int,
        model_name: str,
        temperature: float,
        max_new_tokens: int,
        input_query: str,
        reference_answer: str = "",
        reference_context: str = "",
        expected_format: str = "",
        category: str = "",
        initiated_by: str = "analyst",
        notes: str = "",
    ) -> dict[str, Any]:
        prompt_version = self.prompt_repository.get_prompt_version(prompt_version_id)
        if prompt_version is None:
            raise ValueError("Prompt version not found.")

        generation_settings = GenerationSettings(
            temperature=temperature,
            max_new_tokens=max_new_tokens,
        )
        run_id = self._create_run(
            run_name=run_name,
            run_type="single",
            prompt_version=prompt_version,
            dataset_id=None,
            model_name=model_name,
            settings=generation_settings,
            initiated_by=initiated_by,
            notes=notes,
            metadata={"mode": "single"},
        )
        provider = self.provider_registry.get_provider(model_name)
        context = {
            "input_query": input_query.strip(),
            "reference_answer": reference_answer.strip(),
            "reference_context": reference_context.strip(),
            "expected_format": expected_format.strip(),
            "category": category.strip(),
        }

        try:
            rendered_prompt = self.render_prompt(prompt_version["template_body"], context)
            generation = provider.generate(rendered_prompt, generation_settings)
            evaluation = self.evaluator.evaluate(
                input_query=context["input_query"],
                model_output=generation.text,
                reference_answer=context["reference_answer"],
                reference_context=context["reference_context"],
                expected_format=context["expected_format"],
                latency_ms=generation.latency_ms,
                prompt_tokens=generation.prompt_tokens,
                output_tokens=generation.output_tokens,
            )
            result_id = self._persist_result(
                run_id=run_id,
                dataset_record_id=None,
                context=context,
                rendered_prompt=rendered_prompt,
                generation=generation,
                evaluation=evaluation,
            )
            self.audit_service.log(
                entity_type="evaluation_run",
                entity_id=run_id,
                action="completed_single_run",
                actor=initiated_by,
                details={"result_id": result_id, "model_name": model_name},
            )
            return self._finalize_run(run_id)
        except Exception as error:
            self.run_repository.fail_run(run_id=run_id, completed_at=utc_now_iso(), notes=str(error))
            self.audit_service.log(
                entity_type="evaluation_run",
                entity_id=run_id,
                action="failed_single_run",
                actor=initiated_by,
                details={"error": str(error)},
            )
            raise

    def execute_batch_run(
        self,
        *,
        run_name: str,
        prompt_version_id: int,
        dataset_id: int,
        model_name: str,
        temperature: float,
        max_new_tokens: int,
        initiated_by: str = "analyst",
        notes: str = "",
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> dict[str, Any]:
        prompt_version = self.prompt_repository.get_prompt_version(prompt_version_id)
        if prompt_version is None:
            raise ValueError("Prompt version not found.")

        dataset = self.dataset_repository.get_dataset(dataset_id)
        if dataset is None:
            raise ValueError("Dataset not found.")

        records = self.dataset_repository.get_records(dataset_id)
        generation_settings = GenerationSettings(
            temperature=temperature,
            max_new_tokens=max_new_tokens,
        )
        run_id = self._create_run(
            run_name=run_name,
            run_type="batch",
            prompt_version=prompt_version,
            dataset_id=dataset_id,
            model_name=model_name,
            settings=generation_settings,
            initiated_by=initiated_by,
            notes=notes,
            metadata={"mode": "batch", "record_count": len(records)},
        )
        provider = self.provider_registry.get_provider(model_name)

        try:
            total = len(records)
            for index, record in enumerate(records, start=1):
                context = {
                    "input_query": record["input_query"],
                    "reference_answer": record.get("reference_answer", ""),
                    "reference_context": record.get("reference_context", ""),
                    "expected_format": record.get("expected_format", ""),
                    "category": record.get("category", ""),
                }
                rendered_prompt = self.render_prompt(prompt_version["template_body"], context)
                generation = provider.generate(rendered_prompt, generation_settings)
                evaluation = self.evaluator.evaluate(
                    input_query=context["input_query"],
                    model_output=generation.text,
                    reference_answer=context["reference_answer"],
                    reference_context=context["reference_context"],
                    expected_format=context["expected_format"],
                    latency_ms=generation.latency_ms,
                    prompt_tokens=generation.prompt_tokens,
                    output_tokens=generation.output_tokens,
                )
                self._persist_result(
                    run_id=run_id,
                    dataset_record_id=record["id"],
                    context=context,
                    rendered_prompt=rendered_prompt,
                    generation=generation,
                    evaluation=evaluation,
                )
                if progress_callback:
                    progress_callback(index, total)

            self.audit_service.log(
                entity_type="evaluation_run",
                entity_id=run_id,
                action="completed_batch_run",
                actor=initiated_by,
                details={"dataset_id": dataset_id, "model_name": model_name},
            )
            return self._finalize_run(run_id)
        except Exception as error:
            self.run_repository.fail_run(run_id=run_id, completed_at=utc_now_iso(), notes=str(error))
            self.audit_service.log(
                entity_type="evaluation_run",
                entity_id=run_id,
                action="failed_batch_run",
                actor=initiated_by,
                details={"dataset_id": dataset_id, "error": str(error)},
            )
            raise

    def get_dashboard_snapshot(self) -> dict[str, Any]:
        runs = self.list_runs()
        results = self.list_results()
        total_runs = len(runs)
        total_results = len(results)
        pass_count = sum(1 for row in results if row["effective_pass"])
        fail_count = total_results - pass_count
        high_risk_count = sum(1 for row in results if row["risk_bucket"] == "high")
        avg_score = round(mean(row["overall_score"] for row in results), 4) if results else 0.0
        avg_latency = round(mean(row["latency_ms"] for row in results), 2) if results else 0.0

        model_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        prompt_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in results:
            model_groups[row["model_name"]].append(row)
            prompt_key = f"{row['prompt_template_name']} v{row['version_number']}"
            prompt_groups[prompt_key].append(row)

        model_comparison = [
            {
                "model_name": model_name,
                "result_count": len(group),
                "average_score": round(mean(item["overall_score"] for item in group), 4),
                "pass_rate": round(mean(1.0 if item["effective_pass"] else 0.0 for item in group), 4),
                "average_latency_ms": round(mean(item["latency_ms"] for item in group), 2),
                "high_risk_count": sum(1 for item in group if item["risk_bucket"] == "high"),
            }
            for model_name, group in model_groups.items()
        ]
        model_comparison.sort(key=lambda row: (-row["average_score"], row["average_latency_ms"]))

        prompt_comparison = [
            {
                "prompt_version": prompt_key,
                "result_count": len(group),
                "average_score": round(mean(item["overall_score"] for item in group), 4),
                "pass_rate": round(mean(1.0 if item["effective_pass"] else 0.0 for item in group), 4),
                "high_risk_count": sum(1 for item in group if item["risk_bucket"] == "high"),
            }
            for prompt_key, group in prompt_groups.items()
        ]
        prompt_comparison.sort(key=lambda row: (-row["average_score"], -row["result_count"]))

        latency_trend = [
            {
                "run_name": run["run_name"],
                "started_at": run["started_at"],
                "average_latency_ms": run["average_latency_ms"],
            }
            for run in runs[:10]
        ]
        recent_reviewed_failures = [
            row
            for row in results
            if row.get("review_verdict") and not row["effective_pass"]
        ][:10]

        return {
            "totals": {
                "runs": total_runs,
                "results": total_results,
                "average_score": avg_score,
                "average_latency_ms": avg_latency,
                "pass_rate": round(pass_count / total_results, 4) if total_results else 0.0,
                "high_risk_count": high_risk_count,
            },
            "pass_fail_distribution": {"pass": pass_count, "fail": fail_count},
            "model_comparison": model_comparison,
            "prompt_comparison": prompt_comparison,
            "latency_trend": latency_trend,
            "flagged_cases": [row for row in results if row["risk_bucket"] == "high" or row["flags"]][:20],
            "recent_reviewed_failures": recent_reviewed_failures,
            "recent_runs": runs[:10],
        }
