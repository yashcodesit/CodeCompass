"""Convert chunks or questions into dense vectors for the indexing and search service."""

import re
from functools import lru_cache

from fastembed import SparseTextEmbedding

from core.config import Settings, VOYAGE
from core.models import Chunk


@lru_cache(maxsize=1)
def bm25() -> SparseTextEmbedding:
    return SparseTextEmbedding(model_name="Qdrant/bm25")


def keyword_text(text: str) -> str:
    # Keep exact identifiers and also match the words in snake_case and camelCase.
    names = re.findall(r"[A-Za-z][A-Za-z0-9_]*", text)
    parts = []
    for name in names:
        words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name).replace("_", " ")
        if words != name:
            parts.append(words)
    return " ".join([text, *parts])


def document_text(chunk: Chunk) -> str:
    parts = [f"File: {chunk.path}"]
    if chunk.class_name:
        parts.append(f"Class: {chunk.class_name}")
    if chunk.function_name:
        parts.append(f"Function: {chunk.function_name}")
    return "\n".join([*parts, chunk.text])


class Embedder:
    def __init__(self, settings: Settings, *, threads: int = 2) -> None:
        self.model = settings.embedding_model
        if self.model == VOYAGE:
            from voyageai import Client

            self.client = Client(api_key=settings.voyage_key)
        else:
            from fastembed import TextEmbedding

            self.local = TextEmbedding(model_name=self.model, threads=threads)

    def _encode(self, texts: list[str], input_type: str) -> list[list[float]]:
        if self.model == VOYAGE:
            return self.client.embed(texts, model=self.model, input_type=input_type).embeddings
        return [row.tolist() for row in self.local.embed(texts, batch_size=4)]

    def documents(self, chunks: list[Chunk]) -> list[list[float]]:
        return self._encode([document_text(chunk) for chunk in chunks], "document")

    def question(self, text: str) -> list[float]:
        return self._encode([text], "query")[0]
