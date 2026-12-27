"""Read local settings for the service and return a validated Settings object."""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

JINA = "jinaai/jina-embeddings-v2-base-code"
VOYAGE = "voyage-code-4"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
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
    model = values.get("EMBEDDING_MODEL") or JINA
    if model not in {JINA, VOYAGE}:
        raise ValueError(f"EMBEDDING_MODEL must be {JINA} or {VOYAGE}")
    if model == VOYAGE and not (values.get("VOYAGE_API_KEY") or "").strip():
        raise ValueError("Set VOYAGE_API_KEY to use voyage-code-4")
    return Settings(
        data_dir=path.parent / (values.get("DATA_DIR") or ".data"),
        anthropic_key=values.get("ANTHROPIC_API_KEY") or "",
        voyage_key=values.get("VOYAGE_API_KEY") or "",
        anthropic_model=values.get("ANTHROPIC_MODEL") or "claude-sonnet-5-6",
        embedding_model=model,
        rerank=rerank == "true",
        max_file_bytes=size,
        max_chunk_lines=lines,
    )
