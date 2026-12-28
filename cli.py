"""Parse terminal commands, call the shared service and return a process exit code."""

import argparse
import subprocess
import sys

from core.service import ask, index_repo


def main(args: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CodeCompass")
    commands = parser.add_subparsers(dest="command", required=True)
    index = commands.add_parser("index", help="Index a public GitHub repository")
    index.add_argument("url")
    query = commands.add_parser("ask", help="Ask a question about an indexed snapshot")
    query.add_argument("repo_id")
    query.add_argument("question")
    query.add_argument("--search-only", action="store_true", help="Show matches without an LLM")
    options = parser.parse_args(args)
    try:
        if options.command == "ask":
            result = ask(options.repo_id, options.question, search_only=options.search_only)
            if result.model:
                print(f"Answered by: {result.model}")
            print(result.text)
            for chunk, link in zip(result.sources, result.links, strict=True):
                print(link)
                if not result.model:
                    print(chunk.text.replace("\x1b", "\\x1b"))
            return 0
        print("Indexing repository. The first local run may download the Jina model.", flush=True)
        repo = index_repo(options.url)
    except subprocess.SubprocessError:
        print("Git failed. Check the public repository URL and your connection.", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"{options.command} failed: {exc}", file=sys.stderr)
        return 1
    print(f"Repository ID: {repo.id}\nCommit: {repo.commit}")
    print(f"Chunks: {repo.chunks}\nStatus: {repo.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
