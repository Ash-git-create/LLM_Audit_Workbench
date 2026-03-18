from __future__ import annotations

from app.services.dataset_manager import DatasetManager
from app.services.prompt_manager import PromptManager


SAMPLE_PROMPTS = [
    {
        "name": "Grounded Factual QA",
        "description": "Answer factual questions using only the supplied context and explicitly avoid unsupported claims.",
        "use_case": "Grounded question answering",
        "tags": "sample,grounded,factual",
        "input_variables": "input_query, reference_context, expected_format",
        "change_notes": "Initial seeded prompt",
        "template_body": (
            "You are an internal AI quality evaluation assistant.\n"
            "Answer the user question using only the reference context.\n"
            "If the answer is not supported, say: Insufficient support in the reference context.\n"
            "Keep the response concise and follow this format: {expected_format}\n\n"
            "Question:\n{input_query}\n\n"
            "Reference context:\n{reference_context}\n\n"
            "Answer:"
        ),
    },
    {
        "name": "Support Policy Response",
        "description": "Draft concise support answers grounded in internal policy snippets with structured output.",
        "use_case": "Support and helpdesk policy assistant",
        "tags": "sample,support,policy",
        "input_variables": "input_query, reference_context, expected_format",
        "change_notes": "Initial seeded prompt",
        "template_body": (
            "You are a helpdesk policy assistant.\n"
            "Use only the provided policy excerpt.\n"
            "Do not invent entitlements, timelines, or approvals.\n"
            "If the policy does not answer the request, say so clearly.\n"
            "Return the response in this format: {expected_format}\n\n"
            "Employee request:\n{input_query}\n\n"
            "Policy excerpt:\n{reference_context}\n\n"
            "Response:"
        ),
    },
]


class BootstrapService:
    def __init__(self, prompt_manager: PromptManager, dataset_manager: DatasetManager) -> None:
        self.prompt_manager = prompt_manager
        self.dataset_manager = dataset_manager

    def ensure_sample_prompts(self) -> None:
        existing_names = {template["name"] for template in self.prompt_manager.list_templates()}
        for prompt in SAMPLE_PROMPTS:
            if prompt["name"] in existing_names:
                continue
            self.prompt_manager.create_template(actor="bootstrap", **prompt)

    def ensure_sample_assets(self) -> None:
        self.ensure_sample_prompts()
        self.dataset_manager.ensure_sample_datasets()
