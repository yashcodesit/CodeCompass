"""Handle web requests with the shared service and return snapshot or answer JSON."""

from fastapi import APIRouter, BackgroundTasks, HTTPException

from api.schemas import IndexRequest, Question, Reply, Snapshot, Source
from core import service

router = APIRouter(prefix="/api/repos")


@router.get("")
def repositories() -> list[Snapshot]:
    return [Snapshot.model_validate(repo) for repo in service.list_repos()]


@router.post("", status_code=202)
def start(body: IndexRequest, tasks: BackgroundTasks) -> Snapshot:
    try:
        repo = service.queue_repo(body.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    tasks.add_task(service.run_index_job, repo)
    return Snapshot.model_validate(repo)


@router.get("/{repo_id}")
def status(repo_id: str) -> Snapshot:
    repo = service.get_repo(repo_id)
    if repo is None:
        raise HTTPException(404, "Repository not found. Select another snapshot.")
    return Snapshot.model_validate(repo)


@router.post("/{repo_id}/ask")
def ask(repo_id: str, body: Question) -> Reply:
    repo = status(repo_id)
    if repo.status != "ready":
        raise HTTPException(409, "Wait for indexing to finish before asking a question.")
    try:
        answer = service.ask(repo_id, body.question)
    except (RuntimeError, ValueError) as exc:
        message = str(exc)
        if message.startswith(("Neither provider", "Set GEMINI_API_KEY", "Set EMBEDDING_MODEL")):
            raise HTTPException(503, message) from None
        raise HTTPException(503, "Search failed. Check the local models and index.") from None
    return Reply(
        text=answer.text,
        model=answer.model,
        sources=[
            Source(path=c.path, start_line=c.start_line, end_line=c.end_line, url=url)
            for c, url in zip(answer.sources, answer.links, strict=True)
        ],
    )
