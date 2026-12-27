# CodeCompass

Ask questions about a public GitHub repository from a browser or terminal. CodeCompass retrieves source code and links each cited range to the exact commit it indexed.

For example, ask **“What greeting is in the README?”** about `octocat/Hello-World`. A grounded answer can point you to [README line 1](https://github.com/octocat/Hello-World/blob/7fd1a60b01f91b314f59955a4e4d4e80d8edf11d/README#L1-L1).

## Install

Use Git, Python 3.11 or newer, and Node.js 22.12+ with npm for the browser app. The project was tested on Windows with Python 3.12 and Node 24. Run these PowerShell commands from the repository root.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm --prefix frontend ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

If you already use uv, run `uv venv --python 3.12 .venv` and `uv pip install -r requirements.txt` in place of the first two commands. On macOS or Linux, create the environment with `python3 -m venv .venv` and use `.venv/bin/python` throughout. The CLI and benchmark work without Node.

Local indexing and evaluation need no provider keys. First use downloads the Jina, BM25 and MiniLM files as needed. Qdrant and SQLite run locally without Docker.

For live answers, set at least one of `GEMINI_API_KEY` and `NVIDIA_API_KEY` in the root `.env`. Set both for automatic fallback. Keep keys out of Git and the frontend. See [Google's Gemini API](https://ai.google.dev/gemini-api/docs/openai) and [NVIDIA's model catalog](https://build.nvidia.com/) for provider access.

## Run the web app

Start the API in one terminal.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Start Vite in another terminal at the same project root.

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

1. Open [CodeCompass](http://127.0.0.1:5173) and choose **Add repository**.
2. Paste `https://github.com/octocat/Hello-World`, select **Index repository** and wait for **Indexed**.
3. Ask the example question. Check the answering model and follow the source link.

Existing snapshots appear in the sidebar. Chat messages stay in the tab until you reload or start a new chat. Each question is searched independently. Stop each server with Ctrl+C.

The [interactive API documentation](http://127.0.0.1:8000/docs) covers creating and listing snapshots, polling job status and asking questions. Use a single worker and keep the app on loopback. It has no authentication.

## Run the CLI

```powershell
.\.venv\Scripts\python.exe cli.py index https://github.com/octocat/Hello-World
.\.venv\Scripts\python.exe cli.py ask REPO_ID "What greeting is in the README?"
```

Replace `REPO_ID` with the full ID printed by the first command. Every indexing run creates a new snapshot. Use the same embedding model when searching it. You can change answer providers without re-indexing.

## How answers are produced

1. Git shallow-clones the repository into temporary storage. CodeCompass reads source as data and never runs cloned code. It skips symlinks, binaries, oversized files, common build outputs, lockfiles and environment files.
2. Tree-sitter splits Python around definitions, preserving decorators and line numbers. Other text and unparseable Python use line windows.
3. Jina embeds code locally. Qdrant stores semantic vectors and BM25 keywords. SQLite stores each snapshot's URL, revision and status.
4. Reciprocal Rank Fusion merges semantic and keyword results. A local MiniLM cross-encoder scores up to 30 candidates. At most eight chunks go to the answer provider.
5. Gemini gets the first attempt by default. If it fails, NVIDIA can receive the same prompt. Each distinct model gets at most one request. Both use the same citation checks. An unsupported citation or lack of evidence yields a no-answer message.

The validator checks source ranges. A real citation can still accompany an incorrect interpretation. Read the linked code before relying on an answer.

## Configuration and privacy

The [example settings](.env.example) contain the defaults. Environment variables override `.env`.

| Setting | Behavior |
| --- | --- |
| `PRIMARY_PROVIDER`, `PRIMARY_MODEL` | Gemini and `gemini-3.8-flash` by default. |
| `FALLBACK_PROVIDER`, `FALLBACK_MODEL` | NVIDIA and `nvidia/nemotron-3-ultra-550b-a55b` by default. |
| `LLM_TIMEOUT_SECONDS` | HTTP timeout in seconds, default 60 per operation. |
| `EMBEDDING_MODEL` | Local `jinaai/jina-embeddings-v2-base-code` or hosted `voyage-code-4` with `VOYAGE_API_KEY`. |
| `RERANK` | Set to `false` to use fusion order without MiniLM. Defaults to `true`. |
| `DATA_DIR` | Defaults to `.data` under the project. Stores eligible source text and indexes. |
| `MAX_FILE_BYTES`, `MAX_CHUNK_LINES` | Default file and chunk limits are 500,000 bytes and 100 lines. |

Questions and retrieved code can go to both answer providers. Hosted Voyage embeddings also send eligible code and query text to Voyage. Provider calls may incur charges. File filters cannot detect every secret. Choose a storage directory outside cloud-synced folders when appropriate.

## Tests and evaluation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m eval.run_eval
```

The benchmark uses [24 labeled questions](eval/questions.json) about the Python application. It runs local models in temporary indexes, leaves saved repositories alone and makes no answer-provider calls. Use the module command from the project root. After the first model download, set `$env:HF_HUB_OFFLINE='1'` to use cached models only.

### Measured results

The Phase 6 run used 21 Python files from CodeCompass, 41 fixed windows and 91 syntax-aware chunks. Both splitters used a 30-line cap for this comparison. The app defaults to 100 lines. Each question had one labeled target. A retrieved chunk counted if its path matched and its range contained the function definition.

| Retrieval strategy | Hits in first 8 | Recall@8 | MRR through rank 30 |
| --- | ---: | ---: | ---: |
| Line windows + Jina | 22/24 | **0.9167** | 0.6092 |
| Tree-sitter + Jina | 21/24 | 0.8750 | 0.5414 |
| Tree-sitter + hybrid | 21/24 | 0.8750 | **0.6175** |
| Tree-sitter + hybrid + MiniLM | 21/24 | 0.8750 | 0.5694 |

Line windows found one more target in the first eight results. Hybrid search placed relevant results earlier on average by reciprocal rank. Reranking moved the embedding compatibility check from rank 5 to 1 but pushed provider selection from rank 1 to 6. It did not improve overall recall on these questions.

Each hit changes Recall@8 by about 4.2 percentage points. A window can include several definitions, and the methods produce different numbers of candidates. This small, single-project comparison measures retrieval only. It cannot establish which strategy works best across repositories or how often generated answers are correct.

### Public repository benchmark

**MiniLM reranking did not improve overall retrieval on these questions.** Hybrid search found the same 34 of 36 targets in the top eight with or without MiniLM. Reranking improved the target rank on 7 questions, left 21 unchanged and lowered 8. Pooled MRR fell from 0.7690 to 0.7250.

| Package | Top-8 hits before → after | Hybrid MRR | Reranked MRR | Higher / same / lower rank |
| --- | ---: | ---: | ---: | ---: |
| Requests | 12 → 12 | 0.9167 | 0.7321 | 1 / 7 / 4 |
| Flask | 12 → 12 | 0.7667 | 0.7847 | 3 / 7 / 2 |
| Packaging | 10 → 10 | 0.6236 | 0.6580 | 3 / 7 / 2 |
| **All questions** | **34 → 34** | **0.7690** | **0.7250** | **7 / 21 / 8** |

The gains on Flask and Packaging were smaller than the loss on Requests. For example, Flask's `find_best_app` rose from fifth to second, while Requests' `raise_for_status` and `dispatch_hook` both fell from first to seventh. All three still counted as top-eight hits. See the [per-question ranks](eval/public/ranks.csv) for all four strategies. A dash means the target was outside the top 30.

| Strategy across all three packages | Hits in first 8 | Recall@8 | MRR through rank 30 |
| --- | ---: | ---: | ---: |
| Line windows + Jina | 31/36 | 0.8611 | 0.4573 |
| Tree-sitter + Jina | 35/36 | **0.9722** | 0.5404 |
| Tree-sitter + hybrid | 34/36 | 0.9444 | **0.7690** |
| Tree-sitter + hybrid + MiniLM | 34/36 | 0.9444 | 0.7250 |

For similar Python questions, try `RERANK=false` in `.env` to skip the extra scoring step. The default remains enabled. No re-indexing is required. These results measure retrieval on a small hand-labeled set. They do not establish which configuration produces more accurate answers.

We compared the same four strategies on 36 new questions across three larger Python packages. Each repository was searched independently. The corpus included every Python file in its package under `src/`, excluding the repository's separate examples, docs and test suites. The 12 file-and-function targets per project were fixed before scoring.

Both chunkers used a 30-line cap. Each question used the same local Jina vector across all strategies. For the paired comparison, MiniLM reordered exactly the 30 candidates from hybrid search. A hit required the labeled file and the function's definition line. Pooled numbers give each question equal weight and exclude the earlier CodeCompass run.

| Snapshot | Questions | Python files | Lines |
| --- | --- | ---: | ---: |
| [Requests](https://github.com/psf/requests/tree/411597aec6a58dd07c89e27edfd3c092fc5a9cb8/src/requests) | [HTTP and sessions](eval/public/requests.json) | 19 | 6,404 |
| [Flask](https://github.com/pallets/flask/tree/49943b5a94413a530761350f04e896f76e8d620e/src/flask) | [Routing and templates](eval/public/flask.json) | 24 | 9,566 |
| [Packaging](https://github.com/pypa/packaging/tree/219904a1428b96bf7031d11738dc45b42c241b2b/src/packaging) | [Versions and metadata](eval/public/packaging.json) | 22 | 13,852 |

<details>
<summary>Reproduce the public benchmark</summary>

Use a recent Git version with [clone --revision](https://git-scm.com/docs/git-clone). From the project root, download each pinned snapshot once. Skip these clone commands if you already have the matching checkouts.

```powershell
git clone --depth=1 --revision=411597aec6a58dd07c89e27edfd3c092fc5a9cb8 https://github.com/psf/requests.git .data/benchmarks/psf/requests
git clone --depth=1 --revision=49943b5a94413a530761350f04e896f76e8d620e https://github.com/pallets/flask.git .data/benchmarks/pallets/flask
git clone --depth=1 --revision=219904a1428b96bf7031d11738dc45b42c241b2b https://github.com/pypa/packaging.git .data/benchmarks/pypa/packaging
.\.venv\Scripts\python.exe -m eval.run_public
```

To evaluate a single package, append `--repo psf/requests`, `--repo pallets/flask` or `--repo pypa/packaging`. Use `--threads 2` to reduce embedding CPU use. The runner checks the Python file contents before scoring. It reads the checkouts as text, uses temporary local indexes and never calls a hosted LLM. The checkouts remain under the ignored `.data` directory.

</details>

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Clone failed | Use a public, nonempty repository and its HTTPS root URL. Confirm Git is on PATH. |
| Indexing stopped after a restart | Submit the URL again. Background jobs run in memory. |
| Storage is locked | Finish other CLI requests or server jobs using the same Qdrant directory. Use one API worker. |
| Provider unavailable | Inspect each provider's status, quota and account access. Alternative model IDs previously tested here include `gemini-3.5-flash-lite` and `nvidia/nemotron-3.5-super-vl-120b-a12b`. Availability can change. |
| Browser cannot reach the API | Start Uvicorn on port 8000 and use the Vite URL. The static build needs its own `/api` proxy. |

See the [architecture and interview guide](docs/ARCHITECTURE.md) for the file map and design tradeoffs, and the [progress log](docs/PROGRESS.md) for verification history.
