"""Check chat exploration against isolated snapshots and offline providers."""

import json
from contextlib import closing
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from api.main import app
from core.models import Repo, SearchResult
from core.service import ask
from index.repo_db import RepoDB
from index.vector_store import VectorStore
from ingest.chunker import chunk_file
from query.calls import call_target, contextualize

REPO = Repo("sample", "https://github.com/example/demo", "abc123", "ready")
SOURCE = chunk_file("auth.py", "def login_user():\n    return True", 10)[0]
ROUTE = "/api/repos/sample/ask"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GEMINI_API_KEY", "fake")
    monkeypatch.setenv("NVIDIA_API_KEY", "fake")
    RepoDB(tmp_path).save(REPO)
    return TestClient(app)


@pytest.mark.parametrize("path,source", [
    ("a.js", "export function show() { return 1 }"),
    ("a.jsx", "export const show = () => <div/>"),
    ("a.ts", "export const show = (n: number): number => n"),
    ("a.tsx", "export function show(n: number) { return <p>{n}</p> }"),
    ("a.mjs", "export default async function show() {}"),
])
def test_definitions(path, source):
    code = source + "\nexport class UI {\n  render() {\n    show()\n  }\n}"
    parts = chunk_file(path, code, 2)
    assert parts[0].function_name == "show"
    assert [c.function_name for c in parts if c.class_name == "UI" and c.kind == "method"] == [
        "render", "render"
    ]
    assert "\n".join(c.text for c in parts) == code
    assert all(c.text == "\n".join(code.splitlines()[c.start_line-1:c.end_line]) for c in parts)


def test_bad_syntax():
    assert chunk_file("a.ts", "function demo( {", 8)[0].kind == "text"


def test_caller_graph(client, tmp_path):
    chunks = [SOURCE]
    chunks += chunk_file("app.py", '# login_user()\n\ndef enter():\n    auth.login_user()', 1)
    chunks += chunk_file("app.ts", 'const demo = "login_user()"\nconst open = () => login_user()', 1)
    with closing(VectorStore(tmp_path, REPO.id, new_snapshot=True)) as store:
        store.save(chunks, [[1., 0.]] * len(chunks), 0)
    with patch("core.service.search") as search:
        result = ask(REPO.id, "What calls login_user?")
        assert result == ask(REPO.id, "Where is that function called?", symbol="login_user")
        assert not ask(REPO.id, "What calls enter?").sources
        search.assert_not_called()
    assert [c.function_name for c in result.sources] == ["enter", "open"]
    assert "app.py:4" in result.text and "app.ts:2" in result.text
    assert result.links[0].endswith("/abc123/app.py#L2-L4")


def test_context():
    assert call_target("Where is it called?", "") == ""
    assert call_target("What calls `login_user`?", "") == "login_user"
    assert contextualize("Explain this repo", "login_user", "") == "Explain this repo"
    assert "login_user" in contextualize("What does it return?", "Describe login_user", "")
    assert contextualize("How to install?", "Describe login_user", "") == "How to install?"


@pytest.mark.parametrize("mode", ["search", "outage", "answer"])
def test_events(client, mode):
    payload = dict(question="Explain it", previous="Describe login_user", preview=True,
                   search_only=mode == "search")
    with (
        patch("core.service.search", return_value=[SearchResult(SOURCE, 1)]) as search,
        patch("query.llm.gemini.generate", side_effect=TimeoutError("secret")) as first,
        patch("query.llm.nvidia.generate", return_value="" if mode == "outage" else
              '{"claims":[{"text":"True","citations":["C1"]}]}') as second,
    ):
        response = client.post(ROUTE + "/stream", json=payload)
    assert "login_user" in search.call_args.args[1]
    assert "secret" not in response.text
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [e["stage"] for e in events[:-1]] == (
        ["searching"] if mode == "search" else ["searching", "writing"])
    assert first.call_count == second.call_count == int(mode != "search")
    reply = events[-1]["reply"]
    assert bool(reply["model"]) == (mode == "answer")
    assert reply.get("retryable", False) == (mode == "outage")
    if mode == "answer":
        assert reply["claims"] == [{"text": "True", "source_indices": [0]}]
    else:
        assert "claims" not in reply
    assert reply["sources"][0]["text"] == SOURCE.text
    assert reply["sources"][0]["symbol"] == "login_user"


def test_stream_failure(client):
    with patch("core.service.search", side_effect=RuntimeError("secret")):
        response = client.post(ROUTE + "/stream", json={"question": "Where?"})
    assert "secret" not in response.text and "error" in response.text
    assert client.post(ROUTE + "/stream", json={"question": "?", "previous": "a"*1001}).status_code == 422
