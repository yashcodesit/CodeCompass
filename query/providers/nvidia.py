"""Call NVIDIA's Nemotron chat endpoint for the router and return JSON text."""

from query.providers.chat import complete

URL = "https://integrate.api.nvidia.com/v1/chat/completions"


def generate(key: str, model: str, prompt: str, timeout: float) -> str:
    return complete(URL, key, model, prompt, timeout, reasoning_effort="none")
