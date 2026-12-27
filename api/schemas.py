"""Define the JSON requests and public response fields used by the API routes."""

from pydantic import BaseModel, ConfigDict, Field


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class IndexRequest(Request):
    url: str = Field(min_length=1, max_length=256)


class Question(Request):
    question: str = Field(min_length=1, max_length=4000)


class Snapshot(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    url: str
    commit: str
    status: str
    chunks: int


class Source(BaseModel):
    path: str
    start_line: int
    end_line: int
    url: str


class Reply(BaseModel):
    text: str
    model: str
    sources: list[Source]
