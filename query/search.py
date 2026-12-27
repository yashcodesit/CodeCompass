"""Rank the indexed snapshot for the service and return the nearest source chunks."""

from contextlib import closing

from core.config import Settings
from core.models import Repo, SearchResult
from index.embedder import Embedder
from index.vector_store import VectorStore


def search(repo: Repo, question: str, settings: Settings) -> list[SearchResult]:
    if repo.model != settings.embedding_model:
        raise ValueError(f"Set EMBEDDING_MODEL={repo.model} to search this index")
    vector = Embedder(settings).question(question)
    with closing(VectorStore(settings.data_dir, repo.id)) as store:
        return store.search(vector, limit=8)
