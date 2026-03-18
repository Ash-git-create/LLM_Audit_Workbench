from __future__ import annotations

import time
from functools import lru_cache

from app.models.entities import GenerationResponse, GenerationSettings
from app.providers.base import ModelProvider


@lru_cache(maxsize=4)
def _load_huggingface_artifacts(model_id: str, local_files_only: bool):
    import torch
    from transformers import (
        AutoConfig,
        AutoModelForCausalLM,
        AutoModelForSeq2SeqLM,
        AutoTokenizer,
    )

    config = AutoConfig.from_pretrained(model_id, local_files_only=local_files_only)
    tokenizer = AutoTokenizer.from_pretrained(model_id, local_files_only=local_files_only)
    if tokenizer.pad_token is None and tokenizer.eos_token is not None:
        tokenizer.pad_token = tokenizer.eos_token

    if config.is_encoder_decoder:
        model = AutoModelForSeq2SeqLM.from_pretrained(model_id, local_files_only=local_files_only)
    else:
        model = AutoModelForCausalLM.from_pretrained(model_id, local_files_only=local_files_only)
    model.to("cpu")
    model.eval()
    return model, tokenizer, config, torch


class HuggingFaceLocalProvider(ModelProvider):
    provider_name = "huggingface_local"

    def __init__(self, *, model_id: str, local_files_only: bool = False) -> None:
        self.model_id = model_id
        self.local_files_only = local_files_only

    def _artifacts(self):
        return _load_huggingface_artifacts(self.model_id, self.local_files_only)

    def count_tokens(self, text: str) -> int:
        _, tokenizer, _, _ = self._artifacts()
        return len(tokenizer.encode(text, add_special_tokens=False))

    def generate(self, prompt: str, settings: GenerationSettings) -> GenerationResponse:
        model, tokenizer, config, torch = self._artifacts()
        encoded = tokenizer(prompt, return_tensors="pt", truncation=True)
        prompt_tokens = int(encoded["input_ids"].shape[-1])
        generation_kwargs = {
            "max_new_tokens": settings.max_new_tokens,
            "do_sample": settings.temperature > 0,
            "temperature": max(settings.temperature, 1e-5),
            "pad_token_id": tokenizer.pad_token_id,
        }
        if settings.temperature > 0:
            generation_kwargs["top_p"] = 0.95

        started_at = time.perf_counter()
        with torch.inference_mode():
            output_ids = model.generate(**encoded, **generation_kwargs)
        latency_ms = round((time.perf_counter() - started_at) * 1000, 2)

        if config.is_encoder_decoder:
            decoded_ids = output_ids[0]
        else:
            decoded_ids = output_ids[0][prompt_tokens:]

        text = tokenizer.decode(decoded_ids, skip_special_tokens=True).strip()
        output_tokens = len(decoded_ids)
        return GenerationResponse(
            text=text,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            output_tokens=int(output_tokens),
            model_name=self.model_id,
            provider_name=self.provider_name,
            estimated_cost_usd=0.0,
        )
