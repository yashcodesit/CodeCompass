"""Rank the indexed snapshot for the service and return the nearest source chunks."""

import logging
from collections.abc import Iterator
from contextlib import closing, contextmanager
from threading import Lock

from core.config import Settings
from core.models import Chunk, Repo, SearchResult
from index.embedder import Embedder
from index.vector_store import VectorStore
from query.rerank import rerank

# Two readers may open the same local directory, especially for legacy indexes.
_read_lock = Lock()


@contextmanager
def open_snapshot(settings: Settings, repo: Repo) -> Iterator[VectorStore]:
    with _read_lock, closing(VectorStore(settings.data_dir, repo.id)) as store:
        yield store


def fuse(dense: list[SearchResult], sparse: list[SearchResult]) -> list[SearchResult]:
    """Combine ranks because cosine similarity and BM25 scores use different scales."""
    scores: dict[Chunk, float] = {}
    for ranking in (dense, sparse):
        for rank, hit in enumerate(ranking, start=1):
            scores[hit.chunk] = scores.get(hit.chunk, 0.0) + 1 / (60 + rank)
    ordered = sorted(scores, key=scores.__getitem__, reverse=True)
    return [SearchResult(chunk, scores[chunk]) for chunk in ordered[:30]]


def protect_semantic(ranked: list[SearchResult], dense: list[SearchResult]) -> list[SearchResult]:
    """Reserve slot eight for the best semantic match while keeping a unique top 30."""
    if not dense or any(hit.chunk == dense[0].chunk for hit in ranked[:8]):
        return ranked
    tail = [hit for hit in ranked[7:] if hit.chunk != dense[0].chunk]
    return (ranked[:7] + [dense[0]] + tail)[:30]


def search(repo: Repo, question: str, settings: Settings) -> list[SearchResult]:
    if repo.model != settings.embedding_model:
        raise ValueError(f"Set EMBEDDING_MODEL={repo.model} to search this index")
    vector = Embedder(settings).question(question)
    with open_snapshot(settings, repo) as store:
        dense = store.search(vector, limit=30)
        sparse = store.keyword_search(question, limit=30)
    candidates = fuse(dense, sparse)
    ranked = rerank(question, candidates, limit=30) if settings.rerank else candidates
    selected = protect_semantic(ranked, dense)[:8] if settings.rerank else ranked[:8]
    logger = logging.getLogger(__name__)
    if logger.isEnabledFor(logging.DEBUG):
        for stage, hits in (("dense", dense), ("keyword", sparse), ("fusion", candidates),
                            ("ranked", ranked)):
            positions = {hit.chunk: i for i, hit in enumerate(hits, 1)}
            logger.debug("%s ranks in prompt order: %s", stage,
                         [positions.get(hit.chunk) for hit in selected])
    return selected
