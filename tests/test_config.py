"""Check settings for pytest and report invalid limits or exposed keys."""

from pathlib import Path

import pytest

from core.config import load_settings


def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL", "MAX_CHUNK_LINES", "RERANK"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / ".env"
    path.write_text("ANTHROPIC_API_KEY=hidden123\nRERANK=false\nMAX_CHUNK_LINES=9")
    settings = load_settings(path)
    assert settings.anthropic_key == "hidden123"
    assert "hidden123" not in repr(settings)
    assert settings.anthropic_model == "claude-sonnet-5-6"
    assert not settings.rerank
    assert settings.max_chunk_lines == 9
    monkeypatch.setenv("MAX_CHUNK_LINES", "0")
    with pytest.raises(ValueError):
        load_settings(path)
