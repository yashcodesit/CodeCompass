"""Define the JSON requests and public response fields used by the API routes."""

from pydantic import BaseModel, ConfigDict, Field


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class IndexRequest(Request):
    url: str = Field(min_length=1, max_length=256)


class Question(Request):
    preview: bool = False
    search_only: bool = False
    previous: str = Field(default="", max_length=1000)
    symbol: str = Field(default="", max_length=128)
    question: str = Field(min_length=1, max_length=4000)


class Snapshot(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    url: str
    commit: str
    status: str
    chunks: int


class Source(BaseModel):
    text: str | None = None
    symbol: str | None = None
    path: str
    start_line: int
    end_line: int
    url: str


class ClaimView(BaseModel):
    text: str
    source_indices: list[int]


class Reply(BaseModel):
    claims: list[ClaimView] | None = None
    retryable: bool | None = None
    text: str
    model: str
    sources: list[Source]
