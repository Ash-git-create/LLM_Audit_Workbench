from __future__ import annotations

from statistics import mean

from app.config import Settings
from app.services.audit_service import AuditService
from app.services.run_manager import RunManager


class ReportGenerator:
    def __init__(
        self,
        *,
        settings: Settings,
        run_manager: RunManager,
        audit_service: AuditService,
    ) -> None:
        self.settings = settings
        self.run_manager = run_manager
        self.audit_service = audit_service

    def _build_recommendations(self, run: dict, results: list[dict]) -> list[str]:
        recommendations: list[str] = []
        if run["pass_rate"] < 0.70:
            recommendations.append("Revise the prompt instructions and compare a tighter prompt version on the same dataset.")
        if run["average_hallucination_risk"] > 0.40:
            recommendations.append("Strengthen grounding instructions and trim prompt scope to reduce unsupported claims.")
        if any("format_failure" in result["flags"] for result in results):
            recommendations.append("Add explicit output format examples or stricter formatting instructions in the prompt.")
        if any("grounding_failure" in result["flags"] for result in results):
            recommendations.append("Inject clearer context blocks and require citation-style evidence in the response.")
        if not recommendations:
            recommendations.append("Promote this prompt version to a broader test dataset and continue monitoring latency and review drift.")
        return recommendations

    def generate_run_report(self, *, run_id: int, actor: str = "analyst") -> tuple[str, str]:
        run = self.run_manager.get_run_detail(run_id)
        if run is None:
            raise ValueError("Run not found.")

        results = run["results"]
        failed_results = [result for result in results if not result["effective_pass"]]
        reviewer_notes = [result["review_notes"] for result in results if result.get("review_notes")]
        recommendations = self._build_recommendations(run, results)
        failed_examples = failed_results[:5]
        semantic_scores = [result["semantic_similarity"] for result in results if result["semantic_similarity"] is not None]
        grounded_scores = [result["groundedness"] for result in results if result["groundedness"] is not None]

        report = f"""# {self.settings.app_name}

## Evaluation Summary

- Evaluation date: {run.get('completed_at') or run.get('started_at')}
- Run name: {run['run_name']}
- Dataset: {run.get('dataset_name') or 'Manual single inference'}
- Prompt: {run['prompt_template_name']} v{run['version_number']}
- Model: {run['model_name']}
- Run type: {run['run_type']}
- Status: {run['status']}

## Average Metrics

- Average overall score: {run['average_overall_score']:.2f}
- Pass rate: {run['pass_rate']:.2%}
- Average latency: {run['average_latency_ms']:.2f} ms
- Average hallucination risk: {run['average_hallucination_risk']:.2f}
- Average semantic similarity: {(mean(semantic_scores) if semantic_scores else 0.0):.2f}
- Average groundedness: {(mean(grounded_scores) if grounded_scores else 0.0):.2f}
- Prompt tokens: {run['total_prompt_tokens']}
- Output tokens: {run['total_output_tokens']}
- Estimated cost: ${run['estimated_cost_usd']:.2f}

## Governance Summary

This run was evaluated with local, explainable heuristics for relevance, semantic match, groundedness, hallucination risk, and format compliance. Results with low support or high hallucination risk were flagged for manual review. Human review overrides, when present, should be treated as the final operational decision.

## Failed Examples
"""

        if not failed_examples:
            report += "\nNo failed examples were recorded in this run.\n"
        else:
            for index, item in enumerate(failed_examples, start=1):
                report += f"""
### Failed Example {index}

- Input query: {item['input_query']}
- Output: {item['model_output']}
- Overall score: {item['overall_score']:.2f}
- Risk bucket: {item['risk_bucket']}
- Flags: {", ".join(item['flags']) if item['flags'] else 'None'}
- Reviewer verdict: {item.get('review_verdict') or 'Not reviewed'}
- Reviewer notes: {item.get('review_notes') or 'None'}
"""

        report += "\n## Reviewer Notes\n\n"
        if reviewer_notes:
            for note in reviewer_notes[:10]:
                report += f"- {note}\n"
        else:
            report += "- No reviewer notes captured for this run.\n"

        report += "\n## Recommendations\n\n"
        for recommendation in recommendations:
            report += f"- {recommendation}\n"

        filename = f"governance_report_run_{run_id}.md"
        self.audit_service.log(
            entity_type="evaluation_run",
            entity_id=run_id,
            action="report_generated",
            actor=actor,
            details={"filename": filename},
        )
        return filename, report
