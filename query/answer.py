"""Check claims from either provider and return a cited answer to the service."""

import re
from dataclasses import replace
from urllib.parse import quote

from core.config import Settings
from core.models import Answer, Chunk, CitedClaim, Repo
from query.llm import Response, generate
from query.prompt import chunk_map, citation

NOT_FOUND = Answer("I couldn't find an answer in the retrieved code.", (), ())


def citation_error(chunks: list[Chunk], response: Response) -> str | None:
    available = chunk_map(chunks)
    for claim in response.claims:
        text = claim.text.strip()
        inline_source = re.search(r":\s*\d+\s*[-–]\s*\d+|https?://|#L\d+", text, re.I)
        if not text or not claim.citations or inline_source:
            return "missing citation or invalid claim text"
        if any(label not in available for label in claim.citations):
            return "unknown citation ID"
    return None


def with_sources(repo: Repo, text: str, chunks: list[Chunk]) -> Answer:
    links = tuple(
        f"{repo.url}/blob/{repo.commit}/{quote(c.path)}#L{c.start_line}-L{c.end_line}"
        for c in chunks
    )
    return Answer(text, tuple(chunks), links)


def validate_answer(repo: Repo, chunks: list[Chunk], response: Response) -> Answer:
    if citation_error(chunks, response):
        return NOT_FOUND
    available = chunk_map(chunks)
    indices: dict[str, int] = {}
    claims = []
    lines = []
    for claim in response.claims:
        text = claim.text.strip()
        labels = list(dict.fromkeys(claim.citations))
        for label in labels:
            indices.setdefault(label, len(indices))
        claims.append(CitedClaim(text, tuple(indices[label] for label in labels)))
        ranges = [citation(available[label]) for label in labels]
        lines.append(f"{text} [{', '.join(ranges)}]")
    if not lines:
        return NOT_FOUND
    result = with_sources(repo, "\n".join(lines), [available[key] for key in indices])
    return replace(result, claims=tuple(claims))


def answer(settings: Settings, repo: Repo, chunks: list[Chunk], prompt: str) -> Answer:
    if not chunks:
        return NOT_FOUND
    response, model = generate(settings, prompt, check=lambda reply: citation_error(chunks, reply))
    return replace(validate_answer(repo, chunks, response), model=model)
