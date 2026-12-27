"""Check Python boundaries and line citations for pytest and report mismatches."""

import pytest

from ingest.chunker import chunk_file


def test_python() -> None:
    text = """import os
@register
class User:
    "Profile"
    @staticmethod
    async def login():
        return True

@cache
def run():
    pass
run()
"""
    chunks = chunk_file("app.py", text, 100)
    assert [(c.kind, c.start_line, c.end_line) for c in chunks] == [
        ("module", 1, 1), ("class", 2, 4), ("method", 5, 7),
        ("function", 9, 11), ("module", 12, 12),
    ]
    assert chunks[2].class_name == "User"
    assert chunks[2].function_name == "login"
    for chunk in chunks:
        assert chunk.text == "\n".join(text.splitlines()[chunk.start_line - 1:chunk.end_line])


def test_long_function() -> None:
    chunks = chunk_file("a.py", "def f():\n    x = 1\n    return x\n", 2)
    assert [(c.function_name, c.start_line, c.end_line) for c in chunks] == [
        ("f", 1, 2), ("f", 3, 3),
    ]


@pytest.mark.parametrize("path", ["a.md", "broken.py"])
def test_line_fallback(path: str) -> None:
    chunks = chunk_file(path, "def (\nb\nc", 2)
    assert [c.text for c in chunks] == ["def (\nb", "c"]
    assert chunk_file(path, "", 2) == []
