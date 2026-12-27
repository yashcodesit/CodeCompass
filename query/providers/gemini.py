"""Call Google's Gemini chat endpoint for the router and return JSON text."""

from query.providers.chat import complete

URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


def generate(key: str, model: str, prompt: str, timeout: float) -> str:
    return complete(URL, key, model, prompt, timeout, response_format={"type": "json_object"})
