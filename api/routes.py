"""Handle web requests with the shared service and return snapshot or answer JSON."""

import json

from fastapi.responses import StreamingResponse
from fastapi import APIRouter, BackgroundTasks, HTTPException

from api.schemas import ClaimView, IndexRequest, Question, Reply, Snapshot, Source
from core import service
from core.models import Answer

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


def require_ready(repo_id: str) -> None:
    repo = status(repo_id)
    if repo.status != "ready":
        raise HTTPException(409, "Wait for indexing to finish before asking a question.")


@router.post("/{repo_id}/ask/stream")
def stream(repo_id: str, body: Question) -> StreamingResponse:
    require_ready(repo_id)

    def events():
        try:
            for event in service.ask_events(repo_id, **body.model_dump(exclude={"preview"})):
                if isinstance(event, Answer):
                    data = {"reply": reply(event, body.preview).model_dump(exclude_none=True)}
                else:
                    data = {"stage": event}
                yield json.dumps(data) + "\n"
        except Exception:
            yield json.dumps({"error": "Search failed. Check the local models and index."}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@router.post("/{repo_id}/ask", response_model_exclude_none=True)
def ask(repo_id: str, body: Question) -> Reply:
    require_ready(repo_id)
    options = body.model_dump(exclude={"question", "preview"}, exclude_defaults=True)
    try:
        answer = service.ask(repo_id, body.question, **options)
    except (RuntimeError, ValueError) as exc:
        message = str(exc)
        if message.startswith(("Neither provider", "Set GEMINI_API_KEY", "Set EMBEDDING_MODEL")):
            raise HTTPException(503, message) from None
        raise HTTPException(503, "Search failed. Check the local models and index.") from None
    return reply(answer, body.preview)


def reply(answer: Answer, preview: bool) -> Reply:
    return Reply(
        text=answer.text,
        model=answer.model,
        claims=[ClaimView(text=c.text, source_indices=list(c.source_indices))
                for c in answer.claims] if preview and answer.claims else None,
        retryable=True if preview and answer.retryable else None,
        sources=[
            Source(path=c.path, start_line=c.start_line, end_line=c.end_line, url=url,
                   text=c.text if preview else None, symbol=c.function_name if preview else None)
            for c, url in zip(answer.sources, answer.links, strict=True)
        ],
    )
