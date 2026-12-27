"""Read local settings for the service and return a validated Settings object."""

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

JINA = "jinaai/jina-embeddings-v2-base-code"
VOYAGE = "voyage-code-4"


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    gemini_key: str = field(repr=False)
    nvidia_key: str = field(repr=False)
    voyage_key: str = field(repr=False)
    primary_provider: str
    primary_model: str
    fallback_provider: str
    fallback_model: str
    llm_timeout_seconds: float
    embedding_model: str
    rerank: bool
    max_file_bytes: int
    max_chunk_lines: int


def load_settings(path: Path = Path(__file__).resolve().parents[1] / ".env") -> Settings:
    values = {**dotenv_values(path), **os.environ}
    rerank = (values.get("RERANK") or "false").lower()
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
    try:
        timeout = float(values.get("LLM_TIMEOUT_SECONDS") or "60")
    except ValueError:
        raise ValueError("LLM_TIMEOUT_SECONDS must be a number") from None
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("LLM_TIMEOUT_SECONDS must be finite and positive")
    return Settings(
        data_dir=path.parent / (values.get("DATA_DIR") or ".data"),
        gemini_key=(values.get("GEMINI_API_KEY") or "").strip(),
        nvidia_key=(values.get("NVIDIA_API_KEY") or "").strip(),
        voyage_key=values.get("VOYAGE_API_KEY") or "",
        primary_provider=(values.get("PRIMARY_PROVIDER") or "gemini").strip().lower(),
        primary_model=(values.get("PRIMARY_MODEL") or "gemini-3.5-flash-lite").strip(),
        fallback_provider=(values.get("FALLBACK_PROVIDER") or "nvidia").strip().lower(),
        fallback_model=(values.get("FALLBACK_MODEL") or "nvidia/nemotron-3.5-super-vl-120b-a12b").strip(),
        llm_timeout_seconds=timeout,
        embedding_model=model,
        rerank=rerank == "true",
        max_file_bytes=size,
        max_chunk_lines=lines,
    )
