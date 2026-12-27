"""Ask Claude for structured claims and return an Answer with verified source links."""

import re
from urllib.parse import quote

from anthropic import Anthropic, APIError
from pydantic import BaseModel

from core.config import Settings
from core.models import Answer, Chunk, Repo
from query.prompt import SYSTEM, citation

NOT_FOUND = Answer("I couldn't find an answer in the retrieved code.", (), ())


class Claim(BaseModel):
    text: str
    citations: list[str]


class Response(BaseModel):
    claims: list[Claim]


def validate_answer(repo: Repo, chunks: list[Chunk], response: Response) -> Answer:
    available = {citation(c): c for c in chunks}
    sources: dict[str, Chunk] = {}
    lines = []
    for claim in response.claims:
        text = claim.text.strip()
        inline_source = re.search(r":\s*\d+\s*[-–]\s*\d+|https?://|#L\d+", text, re.I)
        if not text or not claim.citations or inline_source:
            return NOT_FOUND
        labels = list(dict.fromkeys(claim.citations))
        for label in labels:
            if label not in available:
                return NOT_FOUND
            sources[label] = available[label]
        lines.append(f"{text} [{', '.join(labels)}]")
    if not lines:
        return NOT_FOUND
    links = tuple(
        f"{repo.url}/blob/{repo.commit}/{quote(c.path)}#L{c.start_line}-L{c.end_line}"
        for c in sources.values()
    )
    return Answer("\n".join(lines), tuple(sources.values()), links)


def answer(settings: Settings, repo: Repo, chunks: list[Chunk], prompt: str) -> Answer:
    if not chunks:
        return NOT_FOUND
    try:
        with Anthropic(api_key=settings.anthropic_key, timeout=60.0) as client:
            message = client.messages.parse(
                model=settings.anthropic_model,
                max_tokens=1500,
                system=SYSTEM,
                messages=[{"role": "user", "content": prompt}],
                output_format=Response,
            )
    except APIError as exc:
        raise RuntimeError("Claude request failed. Check the API key, model and connection.") from exc
    if message.stop_reason != "end_turn" or message.parsed_output is None:
        raise RuntimeError("Claude did not return a complete answer. Try a narrower question.")
    return validate_answer(repo, chunks, message.parsed_output)
