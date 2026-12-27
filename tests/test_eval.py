"""Check benchmark labels, metrics and all retrieval paths offline for pytest."""

from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from core.models import Chunk, SearchResult
from eval.run_eval import (
    STRATEGIES, WINDOW, Question, corpus, evaluate, first_rank, line_chunks, metrics, questions,
)


def test_metrics() -> None:
    recall, mrr = metrics([1, 8, 9, None])
    assert recall == 0.5
    assert mrr == pytest.approx((1 + 1 / 8 + 1 / 9) / 4)
    assert metrics([None]) == (0, 0)
    with pytest.raises(ValueError, match="No ranks"):
        metrics([])


def test_line_target() -> None:
    text = "x = 1\n" * WINDOW + "def run(): pass\n"
    first, last = line_chunks("main.py", text)
    target = Question("Where?", "main.py", "run", WINDOW + 1)
    other = Chunk("other.py", 1, 100, "def run(): pass", "function", function_name="run")
    hits = [SearchResult(c, 1.0) for c in (other, first, last)]
    assert first_rank(target, hits[:2]) is None
    assert first_rank(target, hits) == 3
    assert last.start_line == last.end_line == WINDOW + 1
    assert line_chunks("empty.py", "") == []


def test_labels() -> None:
    files = corpus()
    cases = questions(files)
    assert len(cases) == len({case.question for case in cases}) == 24
    assert all(path.endswith(".py") for path in files)
    assert all(not path.startswith(("eval/", "tests/")) for path in files)


@pytest.mark.parametrize("source", ["", "def run(): pass\ndef run(): pass"])
def test_invalid_label(tmp_path: Path, source: str) -> None:
    path = tmp_path / "questions.json"
    path.write_text('[{"question":"Where?","file":"main.py","function":"run"}]')
    with pytest.raises(ValueError, match="Expected one definition"):
        questions({"main.py": source}, path)


@pytest.mark.usefixtures("offline_bm25")
def test_pipeline() -> None:
    files = {"app.py": "def login(): pass\ndef logout(): pass"}
    cases = [Question("login", "app.py", "login", 1)]
    encoder = Mock()
    encoder.question.return_value = [1.0, 0.0]
    encoder.documents.side_effect = lambda batch: [
        [1.0, 0.0] if "login" in chunk.text else [0.0, 1.0] for chunk in batch
    ]
    with patch("query.rerank._model") as model:
        model.return_value.rerank.return_value = [0.0, 1.0]
        results = evaluate(files, cases, encoder)
    assert list(results) == list(STRATEGIES)
    assert list(results.values()) == [[1], [1], [1], [2]]
    encoder.question.assert_called_once_with("login")
    assert encoder.documents.call_count == 2
