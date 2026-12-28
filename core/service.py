"""Coordinate indexing and questions for CLI and API callers and return Repo or Answer."""

from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from core.config import Settings, load_settings
from core.models import Answer, Chunk, Repo
from index.embedder import Embedder
from index.repo_db import RepoDB
from index.vector_store import VectorStore
from ingest.chunker import chunk_file
from ingest.clone import clone_repo, normalize_url
from ingest.filters import iter_files
from query.answer import NOT_FOUND, answer, with_sources
from query.llm import ProvidersUnavailable
from query.calls import call_target, callers, contextualize
from query.prompt import build_prompt
from query.search import search


def list_repos() -> list[Repo]:
    return RepoDB(load_settings().data_dir).all()


def get_repo(repo_id: str) -> Repo | None:
    return RepoDB(load_settings().data_dir).get(repo_id)


def queue_repo(url: str) -> Repo:
    settings = load_settings()
    repo = Repo(uuid4().hex, normalize_url(url.strip()), "", "queued", settings.embedding_model)
    RepoDB(settings.data_dir).save(repo)
    return repo


def run_index_job(repo: Repo) -> None:
    try:
        index_repo(repo.url, job=repo)
    except Exception:
        # Keep background failures visible through the status endpoint without logging secrets.
        db = RepoDB(load_settings().data_dir)
        current = db.get(repo.id) or repo
        if current.status != "failed":
            db.save(replace(current, status="failed"))


def _chunks(root: Path, settings: Settings) -> Iterator[Chunk]:
    for path, text in iter_files(root, settings.max_file_bytes):
        yield from chunk_file(path, text, settings.max_chunk_lines)


def _index(root: Path, settings: Settings, store: VectorStore, repo: Repo, db: RepoDB) -> int:
    chunks = _chunks(root, settings)
    batch = list(islice(chunks, 8))
    if not batch:
        raise ValueError("No indexable text found in this repository")
    embedder = Embedder(settings)
    count = 0
    while batch:
        store.save(batch, embedder.documents(batch), count)
        count += len(batch)
        db.save(replace(repo, chunks=count))
        batch = list(islice(chunks, 8))
    return count


def index_repo(url: str, *, job: Repo | None = None) -> Repo:
    settings = load_settings()
    db = RepoDB(settings.data_dir)
    if job:
        db.save(replace(job, status="cloning"))
    with TemporaryDirectory() as temp:
        root = Path(temp) / "source"
        repo = clone_repo(url, root)
        repo = replace(repo, id=job.id if job else repo.id, status="indexing",
                       model=settings.embedding_model)
        db.save(repo)
        try:
            with closing(VectorStore(settings.data_dir, repo.id, new_snapshot=True)) as store:
                try:
                    count = _index(root, settings, store, repo, db)
                    db.save(replace(repo, status="keywords", chunks=count))
                    store.ensure_keywords()
                except Exception:
                    store.delete()
                    raise
            # Publish only after Qdrant has released the new snapshot's directory.
            ready = replace(repo, status="ready", chunks=count)
            db.save(ready)
        except Exception:
            db.save(replace(repo, status="failed"))
            raise
        return ready


def ask(repo_id: str, question: str, **options) -> Answer:
    for event in ask_events(repo_id, question, **options):
        if isinstance(event, Answer):
            return event
    raise RuntimeError("Missing answer")


def ask_events(repo_id: str, question: str, *, search_only: bool = False,
               previous: str = "", symbol: str = "") -> Iterator[str | Answer]:
    question = question.strip()
    if not question:
        raise ValueError("Enter a question")
    settings = load_settings()
    repo = RepoDB(settings.data_dir).get(repo_id)
    if repo is None:
        raise ValueError("Unknown repository ID. Use the ID printed by index.")
    if repo.status != "ready":
        raise ValueError(f"Repository is not ready (status: {repo.status})")
    yield "searching"
    target = call_target(question, symbol)
    if target == "":
        yield Answer("Which function do you mean? Try asking “What calls login_user?”", (), ())
        return
    if target:
        yield callers(settings, repo, target)
        return
    question = contextualize(question, previous, symbol)
    chunks = [hit.chunk for hit in search(repo, question, settings)]
    if not chunks:
        yield NOT_FOUND
        return
    if search_only:
        yield with_sources(repo, "Search results", chunks)
        return
    if not settings.gemini_key and not settings.nvidia_key:
        yield with_sources(repo, "No answer keys configured. Showing search results.", chunks)
        return
    yield "writing"
    try:
        result = answer(settings, repo, chunks, build_prompt(question, chunks))
    except ProvidersUnavailable:
        matches = with_sources(repo, "Answer providers failed. Showing search results.", chunks)
        yield replace(matches, retryable=True)
        return
    if not result.sources:
        matches = with_sources(repo, "No supported answer found. Showing search results.", chunks)
        yield replace(matches, retryable=True)
        return
    yield result
