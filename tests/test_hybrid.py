"""Verify keyword persistence, fusion and optional reranking offline for pytest."""

from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import pytest
from fastembed import SparseTextEmbedding

from core.config import load_settings
from core.models import Chunk, Repo, SearchResult
from index.vector_store import VectorStore
from query.rerank import rerank
from query.search import fuse, search


def hit(line: int, score: float = 0.0) -> SearchResult:
    return SearchResult(Chunk("app.py", line, line, f"line {line}", "text"), score)


def test_fusion() -> None:
    results = fuse([hit(1, 0.9), hit(2, 0.1)], [hit(2, 1), hit(3, 900)])
    assert [r.chunk.start_line for r in results] == [2, 1, 3]
    assert results[0].score == pytest.approx(1 / 62 + 1 / 61)
    assert fuse([], []) == []
    assert len(fuse([hit(i) for i in range(40)], [])) == 30


def test_reranker() -> None:
    candidates = [hit(i) for i in range(30)]
    with patch("query.rerank._model") as model:
        model.return_value.rerank.return_value = iter(range(30))
        best = rerank("question", candidates)
        assert [r.chunk.start_line for r in best] == list(range(29, 21, -1))
        assert best[0].score == 29
        assert rerank("question", []) == []
        model.assert_called_once()


@pytest.mark.parametrize("enabled", [False, True])
def test_switch(tmp_path: Path, enabled: bool) -> None:
    settings = replace(load_settings(tmp_path / ".env"), data_dir=tmp_path, rerank=enabled)
    repo = Repo("test", "url", "commit", "ready", settings.embedding_model)
    with (
        patch("query.search.Embedder"),
        patch("query.search.VectorStore") as store,
        patch("query.search.rerank") as rank,
    ):
        store.return_value.search.return_value = [hit(i) for i in range(30)]
        store.return_value.keyword_search.return_value = [hit(90), hit(20)]
        rank.return_value = [hit(90)]
        results = search(repo, "question", settings)
        if enabled:
            rank.assert_called_once()
            assert len(rank.call_args.args[1]) == 30
            assert results == [hit(90)]
        else:
            rank.assert_not_called()
            assert len(results) == 8
            assert results[0].chunk == hit(20).chunk
            assert results[2].chunk == hit(90).chunk


def test_old_snapshot(tmp_path: Path, offline_bm25: SparseTextEmbedding) -> None:
    chunks = [hit(i).chunk for i in range(66)]
    chunks[-1] = replace(chunks[-1], text="def verifyAccessToken(): pass")
    chunks[0] = replace(chunks[0], text="def parse_invoice(): pass")
    with closing(VectorStore(tmp_path, "old")) as store:
        store.save(chunks, [[1.0, 0.0]] * len(chunks), 0)
        assert not store.client.collection_exists(store.keywords)
        assert store.keyword_search("token")[0].chunk == chunks[-1]
        assert store.keyword_search("invoice")[0].chunk == chunks[0]
        assert store.keyword_search("parse_invoice")[0].chunk == chunks[0]
        assert store.keyword_search("the and") == []
        assert store.keyword_search("zzzmissing") == []
    with closing(VectorStore(tmp_path, "old")) as store:
        with patch.object(offline_bm25, "embed", side_effect=AssertionError):
            assert store.keyword_search("verifyAccessToken")[0].chunk == chunks[-1]
        assert store.client.count(store.collection).count == len(chunks)
        store.delete()
        assert not store.client.collection_exists(store.keywords)
