"""Send one chat completion for a provider and return only a complete message."""

import httpx

from query.prompt import SYSTEM, response_format


class TruncatedResponse(ValueError):
    """The provider ran out of output tokens."""


class IncompleteResponse(ValueError):
    """The provider stopped without a complete answer."""


def complete(url: str, key: str, model: str, prompt: str, timeout: float, **options: object) -> str:
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "response_format": response_format(prompt),
        **options,
    }
    with httpx.Client(transport=httpx.HTTPTransport(retries=0), timeout=timeout,
                      follow_redirects=False) as client:
        response = client.post(url, headers={"Authorization": f"Bearer {key}"}, json=body)
        response.raise_for_status()
    choice = response.json()["choices"][0]
    if choice.get("finish_reason") == "length":
        raise TruncatedResponse
    if choice.get("finish_reason") != "stop":
        raise IncompleteResponse
    content = choice["message"]["content"]
    if content is not None and not isinstance(content, str):
        raise TypeError
    return content or ""
