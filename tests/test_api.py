"""Exercise FastAPI with offline clones and fake model answers for pytest."""

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from api.main import app
from core import service
from core.models import Answer, Chunk, Repo
from index.repo_db import RepoDB

URL = "https://github.com/example/project"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return TestClient(app)


@pytest.mark.usefixtures("offline_bm25")
def test_background(client: TestClient) -> None:
    def clone(url: str, root: Path) -> Repo:
        root.mkdir()
        (root / "demo.py").write_text("def demo(): pass")
        return Repo("temporary", url, "abc123", "cloned")

    with patch.object(service, "clone_repo", clone), patch.object(service, "Embedder") as model:
        model.return_value.documents.return_value = [[1.0, 0.0]]
        response = client.post("/api/repos", json={"url": URL})
    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    repo_id = response.json()["id"]
    result = client.get(f"/api/repos/{repo_id}").json()
    assert result == dict(id=repo_id, status="ready", chunks=1, commit="abc123", url=URL)
    assert client.get("/api/repos").json() == [result]


def test_failure(client: TestClient) -> None:
    with patch.object(service, "clone_repo", side_effect=OSError("private failure")) as clone:
        assert client.post("/api/repos", json={"url": "https://example.com/a/b"}).status_code == 422
        clone.assert_not_called()
        repo_id = client.post("/api/repos", json={"url": URL}).json()["id"]
    response = client.get(f"/api/repos/{repo_id}")
    assert "private failure" not in response.text
    assert response.json()["status"] == "failed"
    assert client.post(f"/api/repos/{repo_id}/ask", json={"question": "hi"}).status_code == 409
    assert client.get("/api/repos/missing").status_code == 404
    assert client.post("/api/repos/missing/ask", json={"question": "?"}).status_code == 404


def test_answer(client: TestClient, tmp_path: Path) -> None:
    RepoDB(tmp_path).save(Repo("old", URL, "abc", "ready"))
    route = "/api/repos/old/ask"
    assert client.post(route, json={"question": "   "}).status_code == 422
    chunk = Chunk("demo.py", 2, 4, "private contents", "function")
    link = URL + "/blob/abc/demo.py#L2-L4"
    reply = Answer("<b>demo</b>", (chunk,), (link,), "answer-model")
    with patch.object(service, "ask", return_value=reply) as ask:
        response = client.post(route, json={"question": " Where? "})
        ask.assert_called_once_with("old", "Where?")
    assert response.json() == {
        "text": "<b>demo</b>", "model": "answer-model",
        "sources": [{"path": "demo.py", "start_line": 2, "end_line": 4, "url": link}],
    }
    with patch.object(service, "ask", side_effect=RuntimeError("private failure")):
        response = client.post(route, json={"question": "Where?"})
        assert response.status_code == 503
        assert "private failure" not in response.text
