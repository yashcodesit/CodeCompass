"""Try configured providers once each and return structured claims and the answering model."""

import logging
from collections.abc import Callable

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from core.config import Settings
from query.providers import gemini, nvidia
from query.providers.chat import IncompleteResponse, TruncatedResponse


class ProvidersUnavailable(RuntimeError):
    """No provider produced a usable response."""


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str
    citations: list[str]


class Response(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    claims: list[Claim]


def _http_reason(response: httpx.Response) -> str:
    status = response.status_code
    if status in (401, 403):
        return "access denied, check the key and model permissions"
    if status in (404, 410):
        detail = response.text.lower()
        if "function" in detail and "not found for" in detail and "account" in detail:
            return "model unavailable for this account, check access or change models"
        return "model or endpoint not found"
    if status == 429:
        return "rate or quota limit reached"
    if status >= 500:
        return "provider unavailable, try again later"
    return "request rejected"


def generate(settings: Settings, prompt: str, *,
             check: Callable[[Response], str | None] | None = None) -> tuple[Response, str]:
    providers = {
        "gemini": (gemini.generate, settings.gemini_key),
        "nvidia": (nvidia.generate, settings.nvidia_key),
    }
    tried: set[str] = set()
    failures: list[str] = []
    abstention = None
    for provider, model in (
        (settings.primary_provider, settings.primary_model),
        (settings.fallback_provider, settings.fallback_model),
    ):
        if provider not in providers or not model:
            failures.append("Invalid provider or model configuration")
            continue
        if model in tried:
            continue
        call, key = providers[provider]
        if not key:
            failures.append(f"{provider}: missing API key")
            continue
        tried.add(model)
        try:
            raw = call(key, model, prompt, settings.llm_timeout_seconds)
            if not raw or not raw.strip():
                reason = "empty response"
            else:
                response = Response.model_validate_json(raw)
                if not response.claims:
                    abstention = response, model
                    reason = "no evidence"
                elif any(not claim.text.strip() for claim in response.claims):
                    reason = "empty answer text"
                else:
                    reason = check(response) if check else None
                    if reason is None:
                        return response, model
        except httpx.HTTPStatusError as error:
            status = error.response.status_code
            reason = f"HTTP {status} ({_http_reason(error.response)})"
        except (httpx.TimeoutException, TimeoutError):
            reason = f"timed out after {settings.llm_timeout_seconds:g}s"
        except (httpx.HTTPError, OSError):
            reason = "network connection failed"
        except TruncatedResponse:
            reason = "truncated response"
        except IncompleteResponse:
            reason = "incomplete response"
        except ValidationError as error:
            # Log only a fixed category. Error messages can contain the entire answer.
            code = error.errors(include_input=False, include_context=False)[0]["type"]
            reason = {
                "json_invalid": "invalid answer JSON",
                "missing": "missing answer field",
                "extra_forbidden": "unexpected answer field",
            }.get(code, "incorrect answer field type")
        except (KeyError, IndexError):
            reason = "missing provider field"
        except (TypeError, AttributeError):
            reason = "incorrect provider field type"
        except ValueError:
            reason = "invalid provider JSON"
        # Never include raw provider exceptions, request headers or response bodies.
        failures.append(f"{provider}: {reason}")
        logging.getLogger(__name__).debug("%s: %s", provider, reason)
    if abstention is not None:
        return abstention
    raise ProvidersUnavailable("Neither provider could answer. " + ". ".join(failures))
