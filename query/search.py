"""Rank the indexed snapshot for the service and return the nearest source chunks."""

from contextlib import closing

from core.config import Settings
from core.models import Chunk, Repo, SearchResult
from index.embedder import Embedder
from index.vector_store import VectorStore
from query.rerank import rerank


def fuse(dense: list[SearchResult], sparse: list[SearchResult]) -> list[SearchResult]:
    """Combine ranks because cosine similarity and BM25 scores use different scales."""
    scores: dict[Chunk, float] = {}
    for ranking in (dense, sparse):
        for rank, hit in enumerate(ranking, start=1):
            scores[hit.chunk] = scores.get(hit.chunk, 0.0) + 1 / (60 + rank)
    ordered = sorted(scores, key=scores.__getitem__, reverse=True)
    return [SearchResult(chunk, scores[chunk]) for chunk in ordered[:30]]


def search(repo: Repo, question: str, settings: Settings) -> list[SearchResult]:
    if repo.model != settings.embedding_model:
        raise ValueError(f"Set EMBEDDING_MODEL={repo.model} to search this index")
    vector = Embedder(settings).question(question)
    with closing(VectorStore(settings.data_dir, repo.id)) as store:
        dense = store.search(vector, limit=30)
        sparse = store.keyword_search(question, limit=30)
    candidates = fuse(dense, sparse)
    return rerank(question, candidates) if settings.rerank else candidates[:8]
