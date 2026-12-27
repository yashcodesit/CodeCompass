"""Coordinate indexing and questions for CLI and API callers and return Repo or Answer."""

from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

from core.config import Settings, load_settings
from core.models import Answer, Chunk, Repo
from index.embedder import Embedder
from index.repo_db import RepoDB
from index.vector_store import VectorStore
from ingest.chunker import chunk_file
from ingest.clone import clone_repo
from ingest.filters import iter_files
from query.answer import answer
from query.prompt import build_prompt
from query.search import search


def _chunks(root: Path, settings: Settings) -> Iterator[Chunk]:
    for path, text in iter_files(root, settings.max_file_bytes):
        yield from chunk_file(path, text, settings.max_chunk_lines)


def _index(root: Path, settings: Settings, store: VectorStore) -> int:
    chunks = _chunks(root, settings)
    batch = list(islice(chunks, 8))
    if not batch:
        raise ValueError("No indexable text found in this repository")
    embedder = Embedder(settings)
    count = 0
    while batch:
        store.save(batch, embedder.documents(batch), count)
        count += len(batch)
        batch = list(islice(chunks, 8))
    return count


def index_repo(url: str) -> Repo:
    settings = load_settings()
    with TemporaryDirectory() as temp:
        root = Path(temp) / "source"
        repo = clone_repo(url, root)
        db = RepoDB(settings.data_dir)
        repo = replace(repo, status="indexing", model=settings.embedding_model)
        db.save(repo)
        try:
            with closing(VectorStore(settings.data_dir, repo.id)) as store:
                try:
                    count = _index(root, settings, store)
                    store.ensure_keywords()
                    ready = replace(repo, status="ready", chunks=count)
                    db.save(ready)
                except Exception:
                    store.delete()
                    raise
        except Exception:
            db.save(replace(repo, status="failed"))
            raise
        return ready


def ask(repo_id: str, question: str) -> Answer:
    question = question.strip()
    if not question:
        raise ValueError("Enter a question")
    settings = load_settings()
    repo = RepoDB(settings.data_dir).get(repo_id)
    if repo is None:
        raise ValueError("Unknown repository ID. Use the ID printed by index.")
    if repo.status != "ready":
        raise ValueError(f"Repository is not ready (status: {repo.status})")
    if not settings.gemini_key and not settings.nvidia_key:
        raise ValueError("Set GEMINI_API_KEY or NVIDIA_API_KEY in .env to ask questions")
    results = search(repo, question, settings)
    chunks = [result.chunk for result in results]
    return answer(settings, repo, chunks, build_prompt(question, chunks))
