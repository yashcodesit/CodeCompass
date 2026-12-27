"""Shallow-clone a public GitHub project for the service and return its Repo record."""

import os
import re
import subprocess
from pathlib import Path
from uuid import uuid4

from core.models import Repo


def normalize_url(url: str) -> str:
    match = re.fullmatch(
        r"https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]+)/?",
        url,
    )
    if not match:
        raise ValueError("Expected https://github.com/owner/repository")
    owner, name = match.groups()
    name = name.removesuffix(".git")
    if not name.strip(".") or len(name) > 100:
        raise ValueError("Invalid repository name")
    return f"https://github.com/{owner}/{name}"


def clone_repo(url: str, destination: Path) -> Repo:
    url = normalize_url(url)
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(destination)
    # Ignore personal Git rewrites, credentials, hooks and checkout filters.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="https")

    def git(*args: str) -> str:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull, *args],
            check=True, capture_output=True, text=True, timeout=120, env=env,
        )
        return result.stdout.strip()

    git("-c", "http.followRedirects=false", "clone", "--depth=1", "--no-tags",
        "--", url + ".git", str(destination))
    commit = git("-C", str(destination), "rev-parse", "HEAD")
    return Repo(uuid4().hex, url, commit, "cloned")
