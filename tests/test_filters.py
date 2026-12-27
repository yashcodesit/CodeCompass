"""Check file selection for pytest and report any unwanted files that pass."""

from pathlib import Path

import pytest

from ingest.filters import iter_files


def test_selection(tmp_path: Path) -> None:
    for name in [".git/config", "node_modules/x", "build/x", "dist/x", ".env.local",
                 ".env", "package-lock.json", "poetry.lock", "x.min.js", "src/a.py"]:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("ok")
    (tmp_path / "big").write_bytes(b"x" * 4001)
    (tmp_path / "bundle.js").write_bytes(b"x" * 3000)
    (tmp_path / "binary").write_bytes(b"a\x00")
    (tmp_path / "invalid").write_bytes(b"\xff")
    assert list(iter_files(tmp_path, 4000)) == [("src/a.py", "ok")]


def test_symlink(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    link = tmp_path / "link"
    link.write_text("outside")
    # Windows may require elevated permissions to create real symlinks.
    monkeypatch.setattr(Path, "is_symlink", lambda path: path == link)
    assert not list(iter_files(tmp_path, 100))
