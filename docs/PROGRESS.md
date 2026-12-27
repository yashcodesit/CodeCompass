# CodeCompass progress

## Phase 1 — repository ingestion

Added settings, shared records and helpers for cloning, reading and splitting public repositories. Created all files below. The existing README is unchanged.

| File | What it does |
| --- | --- |
| `.gitignore` | Keeps private instructions, secrets, local data and Python caches out of Git. |
| `.env.example` | Shows the settings and leaves key fields blank. |
| `requirements.txt` | Pins the parser, Python grammar, settings loader and test runner. |
| `core/config.py` | Reads local settings, lets environment variables override them and checks limits. |
| `core/models.py` | Defines repository, chunk, search result and answer records. |
| `ingest/clone.py` | Validates the GitHub address, fetches the latest snapshot and records its commit. |
| `ingest/filters.py` | Skips generated, sensitive, linked, binary and oversized files and yields UTF-8 text. |
| `ingest/chunker.py` | Splits text into source ranges with names and line numbers. |
| `tests/test_config.py` | Checks settings, key privacy and invalid limits. |
| `tests/test_clone.py` | Checks rejected URLs and Git arguments using a simulated Git process. |
| `tests/test_filters.py` | Checks file exclusions, including a simulated symbolic link. |
| `tests/test_chunker.py` | Checks decorators, line ranges, large functions and fallback splitting. |
| `docs/ARCHITECTURE.md` | Explains the design, files and tradeoffs. |
| `docs/PROGRESS.md` | Records changes, commands, test outcomes and remaining work. |

### Try it in PowerShell

Use Python 3.11 or newer and Git. No API key is needed. For a fresh environment with uv, run `uv venv --python 3.12 .venv` and `uv pip install -r requirements.txt`.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -c "from ingest.chunker import chunk_file; print(chunk_file('demo.py', '@cache\ndef greet():\n    return 42', 100))"
```

### Verification

- Python 3.12.13 on Windows, 16 pytest tests passed.
- A live temporary shallow clone of octocat/Hello-World returned commit `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d`. No downloaded code ran.
- Git ignore checks matched both local instruction documents and the local environment file.

### Remaining work

The helpers are independent. Phase 2 will connect them to embeddings, storage and CLI indexing after approval. Search, answers, the web app and evaluation follow later.
