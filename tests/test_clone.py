"""Check URL restrictions and Git calls for pytest without accessing the network."""

from pathlib import Path
from unittest.mock import patch

import pytest

from ingest.clone import clone_repo, normalize_url


@pytest.mark.parametrize("url", [
    "http://github.com/a/b", "https://github.com.evil.org/a/b",
    "https://user@github.com/a/b", "https://github.com/a/..",
    "https://github.com/a/b/tree/main", "https://github.com/a/b?q=1",
    "file:///repo", "https://github.com/a/%2e%2e",
])
def test_invalid(url: str) -> None:
    with pytest.raises(ValueError):
        normalize_url(url)


def test_clone(tmp_path: Path) -> None:
    with patch("ingest.clone.subprocess.run") as run:
        run.return_value.stdout = "a" * 40 + "\n"
        repo = clone_repo("https://github.com/a/b.git/", tmp_path / "repo")
    clone, revision = run.call_args_list
    assert "--depth=1" in clone.args[0]
    assert clone.kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert revision.args[0][-2:] == ["rev-parse", "HEAD"]
    assert repo.commit == "a" * 40
    assert repo.url == "https://github.com/a/b"
