from __future__ import annotations

from abc import ABC, abstractmethod

from app.models.entities import GenerationResponse, GenerationSettings


class ModelProvider(ABC):
    provider_name: str
    model_id: str

    @abstractmethod
    def generate(self, prompt: str, settings: GenerationSettings) -> GenerationResponse:
        raise NotImplementedError

    @abstractmethod
    def count_tokens(self, text: str) -> int:
        raise NotImplementedError
