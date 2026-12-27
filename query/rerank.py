"""Score fused candidates for search and return up to eight locally reranked chunks."""

from functools import lru_cache

from fastembed.rerank.cross_encoder import TextCrossEncoder

from core.models import SearchResult
from index.embedder import document_text


@lru_cache(maxsize=1)
def _model() -> TextCrossEncoder:
    return TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2", threads=2)


def rerank(question: str, candidates: list[SearchResult], *, limit: int = 8) -> list[SearchResult]:
    if len(candidates) < 2:
        return candidates[:limit]
    documents = [document_text(hit.chunk) for hit in candidates]
    scores = _model().rerank(question, documents)
    results = [
        SearchResult(hit.chunk, float(score))
        for hit, score in zip(candidates, scores, strict=True)
    ]
    return sorted(results, key=lambda hit: hit.score, reverse=True)[:limit]
