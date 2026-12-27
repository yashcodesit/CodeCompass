"""Persist repository records for the service and return snapshots by ID."""

import sqlite3
from contextlib import closing
from pathlib import Path

from core.models import Repo


class RepoDB:
    def __init__(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "repos.sqlite3"
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS repos (
                    id TEXT PRIMARY KEY, url TEXT NOT NULL, commit_hash TEXT NOT NULL,
                    status TEXT NOT NULL, model TEXT NOT NULL, chunks INTEGER NOT NULL
                )
            """)

    def save(self, repo: Repo) -> None:
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT OR REPLACE INTO repos VALUES (?, ?, ?, ?, ?, ?)",
                (repo.id, repo.url, repo.commit, repo.status, repo.model, repo.chunks),
            )

    def get(self, repo_id: str) -> Repo | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT id, url, commit_hash, status, model, chunks FROM repos WHERE id = ?",
                (repo_id,),
            ).fetchone()
        return Repo(*row) if row else None

    def all(self) -> list[Repo]:
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                "SELECT id, url, commit_hash, status, model, chunks FROM repos ORDER BY rowid DESC"
            ).fetchall()
        return [Repo(*row) for row in rows]
