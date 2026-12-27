"""Exercise the indexing command with local storage and report persistence or cleanup errors."""

from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

import cli
from core import service
from core.config import JINA, VOYAGE, load_settings
from core.models import Chunk, Repo
from index.embedder import Embedder, document_text
from index.repo_db import RepoDB
from index.vector_store import VectorStore

URL = "https://github.com/example/project"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Mock:
    def clone(url: str, destination: Path) -> Repo:
        destination.mkdir()
        (destination / ".env").write_text("SECRET=ignored")
        (destination / "demo.py").write_text(
            "raise RuntimeError('never execute')\n" +
            "".join(f"def f{i}(): return {i}\n" for i in range(9))
        )
        return Repo("example", url, "abcd", "cloned")

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("EMBEDDING_MODEL", JINA)
    monkeypatch.setattr(service, "clone_repo", clone)
    encoder = Mock()
    encoder.documents.side_effect = lambda chunks: [
        [1.0, 0.0] if c.function_name == "f8" else [0.0, 1.0] for c in chunks
    ]
    monkeypatch.setattr(service, "Embedder", lambda settings: encoder)
    return encoder


@pytest.mark.usefixtures("offline_bm25")
def test_index(project: Mock, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["index", URL]) == 0
    assert "Repository ID: example" in capsys.readouterr().out
    assert project.documents.call_count == 2
    db = RepoDB(tmp_path)
    assert db.get("example") == Repo("example", URL, "abcd", "ready", JINA, 10)
    assert db.get("missing") is None
    with closing(VectorStore(tmp_path, "example")) as store:
        assert store.client.count(store.keywords).count == 10
        hits = store.search([1.0, 0.0], limit=20)
        assert len(hits) == 10
        assert hits[0].chunk.function_name == "f8"
        assert hits[0].chunk.start_line == 10
        assert hits[0].score == pytest.approx(1)


def test_failure(project: Mock, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    project.documents.side_effect = [[[1.0, 0.0]] * 8, RuntimeError("batch failed")]
    assert cli.main(["index", URL]) == 1
    assert "batch failed" in capsys.readouterr().err
    assert RepoDB(tmp_path).get("example").status == "failed"
    with closing(VectorStore(tmp_path, "example")) as store:
        assert not store.client.collection_exists(store.collection)


def test_empty(project: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "iter_files", lambda root, size: iter([]))
    with pytest.raises(ValueError, match="No indexable"):
        service.index_repo(URL)
    project.documents.assert_not_called()


def test_voyage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMBEDDING_MODEL", VOYAGE)
    monkeypatch.setenv("VOYAGE_API_KEY", "")
    with pytest.raises(ValueError, match="VOYAGE_API_KEY"):
        load_settings(tmp_path / ".env")
    monkeypatch.setenv("VOYAGE_API_KEY", "example")
    chunk = Chunk("login.py", 1, 1, "pass", "method", "User", "login")
    assert document_text(chunk) == "File: login.py\nClass: User\nFunction: login\npass"
    with patch("voyageai.Client") as client:
        embed = client.return_value.embed
        embed.return_value.embeddings = [[0.5]]
        encoder = Embedder(load_settings(tmp_path / ".env"))
        assert encoder.documents([chunk]) == [[0.5]]
        embed.assert_called_with([document_text(chunk)], model=VOYAGE, input_type="document")
        assert encoder.question("where?") == [0.5]
        embed.assert_called_with(["where?"], model=VOYAGE, input_type="query")
