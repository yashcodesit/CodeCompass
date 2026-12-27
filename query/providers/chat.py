"""Send one chat completion for a provider and return only a complete message."""

import httpx

from query.prompt import SYSTEM


def complete(url: str, key: str, model: str, prompt: str, timeout: float, **options: object) -> str:
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        **options,
    }
    with httpx.Client(transport=httpx.HTTPTransport(retries=0), timeout=timeout,
                      follow_redirects=False) as client:
        response = client.post(url, headers={"Authorization": f"Bearer {key}"}, json=body)
        response.raise_for_status()
    choice = response.json()["choices"][0]
    if choice.get("finish_reason") != "stop":
        return ""
    return choice["message"]["content"] or ""
