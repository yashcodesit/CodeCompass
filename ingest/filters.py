"""Walk a clone for the service and yield relative paths and readable UTF-8 text."""

import os
from collections.abc import Iterator
from pathlib import Path

SKIP_DIRS = {
    ".git", "node_modules", "build", "dist", "target", "out", ".next",
    ".venv", "venv", "__pycache__", "coverage", ".cache", ".env",
}
LOCK_FILES = {"package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml",
              "bun.lockb", "flake.lock", "composer.lock", "packages.lock.json"}


def skip_file(name: str) -> bool:
    name = name.lower()
    return (
        name.startswith(".env") or name.endswith((".env", ".lock", ".min", ".map"))
        or name in LOCK_FILES or ".min." in name
    )


def iter_files(root: Path, max_bytes: int) -> Iterator[tuple[str, str]]:
    if root.is_symlink():
        return
    for folder, dirs, files in os.walk(root):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if d.lower() not in SKIP_DIRS
                         and not (base / d).is_symlink())
        for name in sorted(files):
            path = base / name
            if skip_file(name) or path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_size > max_bytes:
                continue
            data = path.read_bytes()
            if any(byte < 32 and byte not in b"\t\n\r\f" for byte in data):
                continue
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            if path.suffix.lower() in {".js", ".css", ".mjs"} and any(
                len(line) > 2000 for line in text.split("\n")
            ):
                continue
            yield path.relative_to(root).as_posix(), text
