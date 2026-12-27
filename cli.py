"""Parse terminal commands, call the shared service and return a process exit code."""

import argparse
import subprocess
import sys

from core.service import index_repo


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CodeCompass")
    commands = parser.add_subparsers(required=True)
    index = commands.add_parser("index", help="Index a public GitHub repository")
    index.add_argument("url")
    options = parser.parse_args(args)
    print("Indexing repository. The first local run may download the Jina model.", flush=True)
    try:
        repo = index_repo(options.url)
    except subprocess.SubprocessError:
        print("Git failed. Check the public repository URL and your connection.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Indexing failed: {exc}", file=sys.stderr)
        return 1
    print(f"Repository ID: {repo.id}\nCommit: {repo.commit}")
    print(f"Chunks: {repo.chunks}\nStatus: {repo.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
