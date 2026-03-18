from __future__ import annotations

from app.config import Settings
from app.models.entities import ModelDescriptor
from app.providers.huggingface_local import HuggingFaceLocalProvider


MODEL_CATALOG = [
    ModelDescriptor(
        provider_name="huggingface_local",
        model_id="google/flan-t5-base",
        label="FLAN-T5 Base",
        default=True,
        recommended=True,
        description="Balanced default for CPU laptops with instruction-following behavior.",
    ),
    ModelDescriptor(
        provider_name="huggingface_local",
        model_id="google/flan-t5-small",
        label="FLAN-T5 Small",
        description="Fastest option, useful for lower-memory machines and smoke testing.",
    ),
    ModelDescriptor(
        provider_name="huggingface_local",
        model_id="TinyLlama/TinyLlama-1.1B-Chat-v1.0",
        label="TinyLlama 1.1B Chat",
        description="Higher-memory experimental option for later model comparison.",
    ),
]


class ProviderRegistry:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def list_models(self) -> list[ModelDescriptor]:
        return MODEL_CATALOG

    def get_default_model(self) -> ModelDescriptor:
        for descriptor in MODEL_CATALOG:
            if descriptor.model_id == self.settings.default_model_id:
                return descriptor
        return MODEL_CATALOG[0]

    def get_provider(self, model_id: str):
        return HuggingFaceLocalProvider(
            model_id=model_id,
            local_files_only=self.settings.hf_local_files_only,
        )
