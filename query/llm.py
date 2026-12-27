"""Try configured providers once each and return structured claims and the answering model."""

import httpx
from pydantic import BaseModel

from core.config import Settings
from query.providers import gemini, nvidia


class Claim(BaseModel):
    text: str
    citations: list[str]


class Response(BaseModel):
    claims: list[Claim]


def generate(settings: Settings, prompt: str) -> tuple[Response, str]:
    providers = {
        "gemini": (gemini.generate, settings.gemini_key),
        "nvidia": (nvidia.generate, settings.nvidia_key),
    }
    tried: set[str] = set()
    for provider, model in (
        (settings.primary_provider, settings.primary_model),
        (settings.fallback_provider, settings.fallback_model),
    ):
        if provider not in providers or not model or model in tried:
            continue
        call, key = providers[provider]
        if not key:
            continue
        tried.add(model)
        try:
            raw = call(key, model, prompt, settings.llm_timeout_seconds)
            if not raw or not raw.strip():
                continue
            response = Response.model_validate_json(raw)
            if any(not claim.text.strip() for claim in response.claims):
                continue
            return response, model
        except (httpx.HTTPError, OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            # Provider error bodies and validation errors can contain sensitive data.
            continue
    raise RuntimeError(
        "Neither answer provider returned a usable response. Check GEMINI_API_KEY, "
        "NVIDIA_API_KEY, model names and network access, then try again."
    )
