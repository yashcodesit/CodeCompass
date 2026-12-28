"""Define the records shared by ingestion, indexing and question answering."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Repo:
    id: str
    url: str
    commit: str
    status: str
    model: str = ""
    chunks: int = 0


@dataclass(frozen=True)
class Chunk:
    path: str
    start_line: int
    end_line: int
    text: str
    kind: str
    class_name: str | None = None
    function_name: str | None = None


@dataclass(frozen=True)
class SearchResult:
    chunk: Chunk
    score: float


@dataclass(frozen=True)
class CitedClaim:
    text: str
    source_indices: tuple[int, ...]


@dataclass(frozen=True)
class Answer:
    text: str
    sources: tuple[Chunk, ...]
    links: tuple[str, ...]
    model: str = ""
    claims: tuple[CitedClaim, ...] = ()
    retryable: bool = False
