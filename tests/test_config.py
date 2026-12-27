"""Check settings for pytest and report invalid limits or exposed keys."""

from pathlib import Path

import pytest

from core.config import load_settings


def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("GEMINI_API_KEY", "NVIDIA_API_KEY", "PRIMARY_MODEL", "FALLBACK_MODEL",
                "MAX_CHUNK_LINES", "LLM_TIMEOUT_SECONDS", "RERANK"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / ".env"
    path.write_text("GEMINI_API_KEY=hidden123\nNVIDIA_API_KEY=hidden456\nRERANK=false\nMAX_CHUNK_LINES=9")
    settings = load_settings(path)
    assert settings.gemini_key == "hidden123"
    assert settings.nvidia_key == "hidden456"
    assert "hidden" not in repr(settings)
    assert settings.primary_model == "gemini-3.5-flash-lite"
    assert settings.fallback_model == "nvidia/nemotron-3.5-super-vl-120b-a12b"
    assert settings.llm_timeout_seconds == 60
    assert not settings.rerank
    assert settings.max_chunk_lines == 9
    monkeypatch.setenv("MAX_CHUNK_LINES", "0")
    with pytest.raises(ValueError):
        load_settings(path)


def test_example_matches_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("PRIMARY_MODEL", "FALLBACK_MODEL", "RERANK"):
        monkeypatch.delenv(key, raising=False)
    defaults = load_settings(tmp_path / ".env")
    example = load_settings(Path(".env.example"))
    assert defaults.primary_model == example.primary_model
    assert defaults.fallback_model == example.fallback_model
    assert not defaults.rerank and not example.rerank
    monkeypatch.setenv("RERANK", "true")
    assert load_settings(Path(".env.example")).rerank
