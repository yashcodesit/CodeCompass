"""Read local settings for the service and return a validated Settings object."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


@dataclass(frozen=True)
class Settings:
    anthropic_key: str = field(repr=False)
    voyage_key: str = field(repr=False)
    anthropic_model: str
    embedding_model: str
    rerank: bool
    max_file_bytes: int
    max_chunk_lines: int


def load_settings(path: Path = Path(__file__).resolve().parents[1] / ".env") -> Settings:
    values = {**dotenv_values(path), **os.environ}
    rerank = (values.get("RERANK") or "true").lower()
    if rerank not in {"true", "false"}:
        raise ValueError("RERANK must be true or false")
    size = int(values.get("MAX_FILE_BYTES") or "500000")
    lines = int(values.get("MAX_CHUNK_LINES") or "100")
    if min(size, lines) < 1:
        raise ValueError("File and chunk limits must be positive")
    return Settings(
        anthropic_key=values.get("ANTHROPIC_API_KEY") or "",
        voyage_key=values.get("VOYAGE_API_KEY") or "",
        anthropic_model=values.get("ANTHROPIC_MODEL") or "claude-sonnet-5-6",
        embedding_model=values.get("EMBEDDING_MODEL") or "jinaai/jina-embeddings-v2-base-code",
        rerank=rerank == "true",
        max_file_bytes=size,
        max_chunk_lines=lines,
    )
