"""Supply offline BM25 resources to pytest and return a real FastEmbed encoder."""

from pathlib import Path

import pytest
from fastembed import SparseTextEmbedding


@pytest.fixture
def offline_bm25(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SparseTextEmbedding:
    (tmp_path / "english.txt").write_text("the\nand\n")
    encoder = SparseTextEmbedding(model_name="Qdrant/bm25", specific_model_path=str(tmp_path))
    monkeypatch.setattr("index.vector_store.bm25", lambda: encoder)
    return encoder
