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

## Phase 2 — persistent indexing

Added a terminal command for indexing public repositories and retaining searchable snapshots. The first six files below are new.

| File | Change |
| --- | --- |
| `cli.py` | Runs the index command and prints the repository ID, commit, chunk count and status. |
| `core/service.py` | Connects cloning, filtering, chunking, embedding and storage in batches of eight. |
| `index/embedder.py` | Adds file and symbol names to code and generates local Jina or optional Voyage vectors. |
| `index/vector_store.py` | Writes, searches and deletes local Qdrant collections with source text and line numbers. |
| `index/repo_db.py` | Saves and reads repository metadata and indexing status in SQLite. |
| `tests/test_index.py` | Tests CLI output, multiple batches, persistence, failure cleanup, empty input and mocked Voyage calls. |
| `core/config.py` | Added the storage path and validation of model and Voyage credentials. |
| `core/models.py` | Added the embedding model and chunk count to Repo. |
| `.env.example` | Documented local storage and the optional hosted provider. |
| `requirements.txt` | Pinned FastEmbed, Qdrant client and Voyage SDK versions. |
| `docs/ARCHITECTURE.md` | Explained the full indexing flow, storage choices and local limitations. |
| `docs/PROGRESS.md` | Recorded Phase 2 commands and verification. |

### Try it in PowerShell

```powershell
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe cli.py index https://github.com/octocat/Hello-World
```

Use the environment created in Phase 1. The first local run downloads the Jina model. Save the printed ID for future questions. The default data folder is `.data`. To use hosted embeddings, set `EMBEDDING_MODEL=voyage-code-4` and `VOYAGE_API_KEY` in .env. This sends source chunks to Voyage.

### Verification

- 20 pytest tests passed on Windows with Python 3.12.13. The storage tests used real Qdrant and SQLite with deterministic vectors. Voyage was mocked.
- `uv pip check --offline` verified 75 installed packages.
- Live CLI indexing of octocat/Hello-World at `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d` produced one chunk and a ready record using local Jina. A separate process reopened the index with Hugging Face offline and retrieved README line 1 for “hello world”.

### Remaining work

Phase 3 adds question answering and citations after approval. Sparse retrieval, reranking, API, frontend and evaluation follow in later phases. No live Voyage calls were made.

## Phase 3 — semantic search and cited answers

Added questions about a saved repository snapshot. The first four files below are new.

| File | Change |
| --- | --- |
| `query/search.py` | Checks the embedding model and retrieves up to eight matches from the selected snapshot. |
| `query/prompt.py` | Separates system instructions from the question and untrusted source text. |
| `query/answer.py` | Requests structured claims from Claude, checks citation ranges and builds GitHub links. |
| `tests/test_query.py` | Checks search, CLI answers, SDK parsing, error handling and citation validation offline. |
| `cli.py` | Added ask with a repository ID and question, answer text and source URLs. |
| `core/service.py` | Added snapshot checks and connected retrieval, prompting and answer generation. |
| `requirements.txt` | Pinned Anthropic, Pydantic and the HTTP transport used for offline tests. |
| `.env.example` | Documented when questions and code go to Claude. |
| `docs/ARCHITECTURE.md` | Documented the question flow and the limits of citation validation. |
| `docs/PROGRESS.md` | Recorded Phase 3 commands, checks and remaining work. |

### Try it in PowerShell

Install dependencies in the existing environment. Set `ANTHROPIC_API_KEY` in the local .env file before asking. Keep the embedding model used for indexing. Replace REPO_ID with the ID printed by index.

```powershell
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe cli.py index https://github.com/octocat/Hello-World
.\.venv\Scripts\python.exe cli.py ask REPO_ID "What greeting is in the README?"
```

### Verification

- Final pytest run passed all 31 tests. An initial run had 28 passes and one failure because the mock targeted the wrong transport. An explicit in-memory httpx2 transport now exercises the SDK request and response parser without network access.
- Offline Jina search on the saved Hello-World snapshot retrieved README line 1. The CLI correctly reported the missing key. The dependency check passed for 79 packages.

### Remaining work

No Anthropic key was configured, so live Claude generation was not verified. Phase 4 adds keyword retrieval, rank fusion and reranking after approval.

## After Phase 3 — Gemini with NVIDIA fallback

Replaced the Phase 3 Claude setup. The existing Jina model, repository records and vector collections are unchanged. The first five files are new.

| File | Change |
| --- | --- |
| `query/llm.py` | Tries each configured model once and returns structured claims and the selected model. |
| `query/providers/chat.py` | Sends one authenticated HTTP request with redirects and retries disabled. |
| `query/providers/gemini.py` | Calls the Gemini OpenAI-compatible endpoint in JSON mode. |
| `query/providers/nvidia.py` | Calls NVIDIA chat completions with Nemotron reasoning disabled. |
| `tests/test_llm.py` | Simulates provider failures and checks call order, timeouts, credentials and no retries. |
| `core/config.py` | Reads primary and fallback settings, hides keys and checks the timeout. |
| `core/models.py` | Records the answering model on Answer. |
| `core/service.py` | Accepts either provider key before retrieving evidence. |
| `query/prompt.py` | Specifies a shared JSON claim format. |
| `query/answer.py` | Applies the existing citation checks to either provider's output. |
| `cli.py` | Shows the responding model above the answer. |
| `.env.example` | Lists the new defaults and blank provider keys. |
| `.env` (local only) | Preserved the malformed endpoint line as a comment and set the 60-second timeout. |
| `requirements.txt` | Uses pinned HTTPX for the two REST endpoints and removes the old SDK requirement. |
| `tests/test_config.py` | Checks the new defaults and key privacy. |
| `tests/test_query.py` | Exercises CLI attribution and shared citations with both providers. |
| `docs/ARCHITECTURE.md` | Describes fallback order, privacy and validation. |
| `docs/PROGRESS.md` | Records migration steps and verification. |

### Try it in PowerShell

Use the existing index. Set GEMINI_API_KEY and NVIDIA_API_KEY in the ignored .env file for full fallback coverage. Replace REPO_ID with a saved ID. A live question can send the retrieved chunks to both services and incur charges.

```powershell
uv pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe cli.py ask REPO_ID "What greeting is in the README?"
```

### Verification

- 56 tests passed. Fake providers and HTTP transports covered primary success, missing credentials, timeout, network errors, HTTP errors, empty or incomplete responses, duplicate attempts and both providers failing.
- An offline CLI check used the existing Hello-World index and real local Jina retrieval. Simulated Gemini timeout and NVIDIA success produced the NVIDIA model label and the saved commit's README line 1 link. The two prompts matched.
- The offline dependency check passed for 79 installed packages. Git ignored .env and both local instruction files.

### Remaining work

Live provider responses and account permissions were not tested. React is scheduled for Phase 5. Phase 4 retrieval work is still pending.

## Provider diagnostics and live CLI verification

The original two-provider failure hid the reason each request failed. Updated the CLI error details through the shared router.

| File | Change |
| --- | --- |
| `query/llm.py` | Reports each provider's HTTP status or failure category without returning raw response bodies. |
| `tests/test_llm.py` | Checks timeout, network, 503 and account-specific 404 diagnostics and secret handling. |
| `.env` (ignored) | Selected a working Gemini Flash variant locally after live verification. Repository defaults are unchanged. |
| `docs/PROGRESS.md` | Recorded the reproduction, tests and remaining provider issue. |

Run `.\.venv\Scripts\python.exe -m pytest -q` and `.\.venv\Scripts\python.exe cli.py ask REPO_ID "What greeting is in the README?"` with a saved Hello-World ID.

All 57 tests passed. Live Gemini 3.8 Flash returned HTTP 503 and its native endpoint timed out. NVIDIA returned HTTP 404 for a function unavailable to the account. Gemini 3.7 Flash also returned HTTP 503. Gemini 3.5 Flash Lite answered Hello World! and correctly cited README line 1 using the existing index. The NVIDIA fallback still needs access to an available model.

## Live NVIDIA fallback verification

- `.env` (ignored) changed only the fallback model to `nvidia/nemotron-3.5-super-vl-120b-a12b` after a successful live call.
- `docs/PROGRESS.md` records the test and local configuration check. Repository defaults remain unchanged.
- With Gemini disabled for the test process, the existing ask service retrieved the saved Hello-World snapshot and NVIDIA returned Hello World! with the correct commit link to README line 1. Reloading settings confirmed every other setting stayed unchanged.
- Run `.\.venv\Scripts\python.exe cli.py ask REPO_ID "What greeting is in the README?"` with a saved Hello-World ID. Normal requests still try Gemini first. No re-indexing or further local configuration is needed.

## Phase 5 — FastAPI and React

Added a local web workspace for indexing public repositories, choosing saved snapshots and asking questions with commit-specific source links. The first 17 files are new.

| File | Change |
| --- | --- |
| `api/main.py` | Creates the local FastAPI app and registers the repository routes. |
| `api/routes.py` | Queues indexing, lists snapshots, reports progress and returns answers with source links. |
| `api/schemas.py` | Validates URLs and question lengths and limits public response fields. |
| `frontend/index.html` | Provides the document where React mounts. |
| `frontend/package.json` | Pins frontend dependencies and defines development and build commands. |
| `frontend/package-lock.json` | Locks the dependency tree for reproducible npm installs. |
| `frontend/vite.config.js` | Enables React and proxies development API calls to Uvicorn. |
| `frontend/public/compass.svg` | Draws the folded map and compass on the welcome screen. |
| `frontend/src/main.jsx` | Starts React and loads the stylesheet. |
| `frontend/src/App.jsx` | Manages repository selection, the sidebar, dialogs and status polling. |
| `frontend/src/api.js` | Sends all browser API requests and translates errors into messages. |
| `frontend/src/components/RepoForm.jsx` | Accepts a public GitHub URL and starts indexing. |
| `frontend/src/components/IndexStatus.jsx` | Shows indexing stages, processed chunks and a retry option after failure. |
| `frontend/src/components/ChatWindow.jsx` | Handles questions, loading states, plain-text replies and model names. |
| `frontend/src/components/SourceList.jsx` | Links cited file ranges to the stored GitHub commit. |
| `frontend/src/styles.css` | Styles the desktop workspace and collapsible mobile menu. |
| `tests/test_api.py` | Exercises background jobs, input validation, errors and public answer fields. |
| `core/service.py` | Reserves job IDs, reports real indexing stages, supports snapshot selection and serializes local store access. |
| `index/repo_db.py` | Lists saved snapshots from SQLite. |
| `requirements.txt` | Pins FastAPI and Uvicorn. |
| `.gitignore` | Excludes installed frontend modules and generated builds. |
| `docs/ARCHITECTURE.md` | Documents routes, UI state, data flow and local server limits. |
| `docs/PROGRESS.md` | Records new files, commands and verification. |

### Try it in PowerShell

For a fresh installation in the project environment, run `uv pip install -r requirements.txt` and `npm --prefix frontend ci`. Start the backend from the project root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Start the frontend from a second terminal at the project root.

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173 and choose a snapshot or add a public repository. The API documentation is at http://127.0.0.1:8000/docs. Use a single backend worker. Live questions can use paid provider calls.

### Verification

- `.\.venv\Scripts\python.exe -m pytest -q` passed all 65 tests. `uv pip check --offline` found compatible packages.
- `npm --prefix frontend run build` succeeded. A local check found none of the configured API keys in the build output.
- Browser checks covered the collapsible repository menu, rejection of a non-GitHub URL, live indexing of octocat/Spoon-Knife, progress updates and automatic transition to chat. Switching to the original octocat/Hello-World snapshot and asking about its greeting returned Hello World! from Gemini 3.5 Flash Lite with a commit-specific README line 1 link.

### Remaining work

The chat transcript lives in browser memory. Interrupted indexing tasks need a fresh submission. Phase 6 adds evaluation, the README and final architecture notes after approval.

## Phase 6 — retrieval evaluation and documentation

Compared four strategies on the same 24 questions about the Python application. The run used cached local models and temporary Qdrant collections. Saved snapshots and private settings were unchanged.

| File | Change |
| --- | --- |
| `eval/questions.json` | Added 24 questions with expected files and function names. |
| `eval/run_eval.py` | Added label resolution, two chunking baselines, hybrid retrieval, reranking and metric reporting. |
| `tests/test_eval.py` | Added offline tests for metric calculations, labels, boundaries and end-to-end ranking. |
| `query/rerank.py` | Allowed the evaluator to request all 30 ranked candidates while keeping the application default of eight. |
| `README.md` | Added setup, CLI and web usage, privacy, troubleshooting and measured results. |
| `docs/ARCHITECTURE.md` | Completed the flow diagram, file table, evaluation method and interview questions. |
| `docs/PROGRESS.md` | Recorded the final phase and benchmark limitations. |

### Run from the project root

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m eval.run_eval
```

### Verification

- 71 pytest tests passed. The Vite production build succeeded. The offline dependency check found 83 compatible installed packages.
- The architecture map covered 53 files. The local file links in the README and architecture guide resolved.
- With Hugging Face offline, 21 source files produced 41 fixed windows and 91 AST chunks at a 30-line limit. Line splitting scored 22/24 hits and 0.6092 MRR. AST scored 21/24 and 0.5414. Hybrid scored 21/24 and 0.6175. Hybrid with reranking scored 21/24 and 0.5694. Hits use rank 8, and MRR uses ranks through 30.

### Scope

All six planned phases are complete. This benchmark covers one Python project and retrieval only. Broader cross-project evaluation and human review of generated answers remain open research questions. The results did not change application defaults.

## Public repository benchmark

Ran all four strategies on Requests, Flask and Packaging with 12 new labeled questions per package. The 65 Python files contained 29,822 lines. Each local checkout stayed in the ignored `.data/benchmarks` directory. No cloned code was executed.

| File | Change |
| --- | --- |
| `eval/public/requests.json` | Added HTTP client questions with expected files and functions. |
| `eval/public/flask.json` | Added framework questions with expected files and functions. |
| `eval/public/packaging.json` | Added distribution and version questions with expected files and functions. |
| `eval/run_public.py` | Checks input digests, runs each repository separately and reports pooled metrics and paired changes. |
| `eval/public/ranks.csv` | Saved the 36 sets of first-match ranks for independent checking. |
| `eval/run_eval.py` | Added optional batching by chunk size and progress output for larger runs. |
| `index/embedder.py` | Made the embedding thread count configurable while retaining the two-thread application default. |
| `tests/test_eval.py` | Tested source validation, public labels, size grouping and rank comparisons. |
| `README.md` | Added pinned snapshots, reproduction steps, scores and interpretation. |
| `docs/ARCHITECTURE.md` | Documented the paired design and added the public evaluation files. |
| `docs/PROGRESS.md` | Recorded inputs, results, checks and limitations. |

### Run and verify

Follow the [checkout instructions](BENCHMARKS.md#repeat-the-checks), then run `.\.venv\Scripts\python.exe -m eval.run_public`. The measured run used cached local models with Hugging Face offline. All 75 tests passed with `.\.venv\Scripts\python.exe -m pytest -q`. An independent calculation from the CSV verified label alignment, the published scores and the identical sets of top-eight hits before and after reranking.

Hybrid and reranked search both found 34/36 targets in the first eight. Reranking increased MRR on Flask and Packaging and lowered it on Requests. Pooled MRR fell from 0.7690 to 0.7250. The sample covers Python package source and one target function per question. Generated answer quality remains unmeasured. Runtime defaults stayed unchanged.

## Phase 4 — hybrid search and local reranking

Added BM25 keyword search alongside dense embeddings, fused the results and added optional cross-encoder reranking. Existing provider settings and dense indexes stay in place.

| File | Change |
| --- | --- |
| `query/rerank.py` | New local MiniLM scorer selects up to eight chunks from the fused candidates. |
| `tests/conftest.py` | New fixture supplies a local stopword file to run FastEmbed BM25 offline. |
| `tests/test_hybrid.py` | New tests cover rank fusion, result limits, reranking, identifier matches and persistent keyword upgrades. |
| `index/embedder.py` | Added cached BM25 loading and split identifier words for matching. |
| `index/vector_store.py` | Builds and searches a companion sparse collection and deletes it with the dense snapshot. |
| `core/service.py` | Builds keyword vectors before marking a newly indexed snapshot ready. |
| `query/search.py` | Combines two top-30 result lists using reciprocal ranks and honors RERANK. |
| `tests/test_index.py` | Checks that new indexes include a sparse point for each chunk. |
| `tests/test_query.py` | Checks both retrieval calls and their limits. |
| `docs/ARCHITECTURE.md` | Explains storage, upgrades, fusion and reranking costs. |
| `docs/PROGRESS.md` | Records Phase 4 verification and usage. |

### Try it in PowerShell

Use a saved repository ID. The first search may download BM25 resources and the reranker. The existing pinned FastEmbed and Qdrant packages support both. Set `RERANK=false` in .env to keep fusion order or `RERANK=true` to restore the default. Both settings use hybrid search.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe cli.py ask REPO_ID "Where is the access token verified?"
```

### Verification

- All 62 pytest tests passed, including a 66-chunk upgrade across two batches, reopening the store and deleting both collections.
- With cached models and Hugging Face offline, the earlier Hello-World snapshot retrieved README line 1 using hybrid search. A temporary three-function example retrieved verifyAccessToken for “access token” and ranked it first with the real local reranker enabled and disabled. No answer-provider calls were needed.

### Remaining work

Phase 5 adds FastAPI and React after approval. The Phase 6 evaluation will measure retrieval quality on a larger question set.

## Project documentation and manual citation review — 2026-12-27

- Rewrote `README.md` with PowerShell instructions, settings, data flows, search math, measured results, limitations and a file guide.
- Added `docs/citation-review.xlsx` with one live answer and 60 retrieval questions. No citation verdicts were entered in the deliverable.
- Added the workbook to `docs/ARCHITECTURE.md` and recorded the checks in `docs/PROGRESS.md`.

### Verification

- Ran `.\.venv\Scripts\python.exe -m pytest -q` (75 passed in 9.01 seconds) and `npm --prefix frontend run build` (passed in 2.65 seconds).
- Timed one live run at CodeCompass revision `5ca2694` with cached models and a temporary data directory. Indexing octocat/Hello-World at `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d` took 5.64 seconds for one file and one chunk. Asking “What greeting is in the README?” took 4.48 seconds with Gemini Flash Lite.
- Recomputed the public benchmark scores from all 36 rows in `eval/public/ranks.csv`. Checked local README links and the file list. Reopened the workbook and tested the calculations with sample verdicts on a separate copy.
- Ran `.\.venv\Scripts\python.exe -m eval.run_eval` offline at `5ca2694`. Hybrid MRR was 0.5966 compared with 0.6175 at `2b8fe80`. The other MRR scores and all Recall@8 scores matched the earlier run.

### Remaining work

Open a copy of the workbook, follow each source link and enter Yes or No in column F. Citation accuracy is not measured. The retrieval benchmarks did not measure end-to-end indexing or answer times.

## Live benchmark results — 2026-12-27

- Added the per-repository live results and review instructions to `README.md`. The app at `b91e673` returned 54 Gemini and 6 NVIDIA responses. One failed request was resubmitted and counted once.
- Filled `docs/citation-review.xlsx` with the 60 responses, answering models, commits and 86 claim and source pairs. Two CodeCompass responses had no citations.
- Updated the workbook description in `docs/ARCHITECTURE.md` and recorded verification here in `docs/PROGRESS.md`.

### Verification and remaining work

- Matched the workbook to the benchmark questions and saved FastAPI responses. Checked that verdicts and notes are blank and the reviewed count is zero.
- Ran `.\.venv\Scripts\python.exe -m pytest -q` (75 passed in 14.24 seconds) and `npm --prefix frontend run build` (passed in 4.14 seconds).
- Citation accuracy is **not measured**. Open a copy of Citation review and use column F to record manual verdicts. The separate Hello-World example is excluded.

## Protect semantic matches and retry rejected answers — 2026-12-27

| File | Change |
| --- | --- |
| `query/search.py` | Keeps the strongest semantic match in the first eight when reranking and logs ranks at DEBUG. |
| `query/llm.py` | Tries the fallback for empty claims and failed checks, logs safe reasons and preserves explicit no-evidence responses. |
| `query/answer.py` | Checks citations before provider selection completes and rejects unknown ranges. |
| `eval/run_eval.py` | Scores the protected list as a fifth strategy. |
| `eval/run_public.py` | Compares the effects of reranking and semantic protection separately. |
| `tests/test_hybrid.py` | Checks slot eight, deduplication, disabled reranking and rank diagnostics. |
| `tests/test_llm.py` | Checks fallback on empty claims. |
| `tests/test_query.py` | Covers failed citation checks, shared prompts and no-evidence replies. |
| `tests/test_eval.py` | Checks the fifth strategy and paired comparisons. |
| `README.md` | Reports paired ranks, final providers and first-pass outcomes. |
| `docs/ARCHITECTURE.md` | Describes selection, validation and diagnostics. |
| `docs/citation-review.xlsx` | Records 60 new responses, source links, ranks and fallback reasons. |
| `docs/PROGRESS.md` | Records the run and outstanding review. |

### Verification and remaining work

- Ran `.\.venv\Scripts\python.exe -m pytest -q` (86 passed in 11.06 seconds) and `npm --prefix frontend run build` (passed in 3.04 seconds).
- Used the FastAPI ask route at `132a585` on the saved benchmark indexes. The first pass yielded 59 cited responses. CodeCompass question 11 succeeded on a separate submission. Final totals were 55 Gemini and 5 NVIDIA answers. Both previously uncited questions received citations.
- Compared target positions on the same 60 queries. Protecting the best semantic result increased Recall@8 from 55/60 to 56/60 and MRR through rank 30 from 0.6627 to 0.6641. Use `.\.venv\Scripts\python.exe -m eval.run_eval` for the current tree and `.\.venv\Scripts\python.exe -m eval.run_public` for the pinned public checkouts described in the README. These commands evaluate retrieval without provider calls.
- Reopened the workbook and checked the saved responses, links, rank columns, formulas and empty verdicts. Citation accuracy remains **not measured** until the 89 claim and source pairs are reviewed by hand.

## README refresh — 2026-12-27

- Updated `README.md` with a live CodeCompass example, links to key sections, a shorter setup path, a simplified diagram and expandable reference tables. The results and review workbook are unchanged.
- Recorded the checks in `docs/PROGRESS.md`. Open the README on GitHub and follow Quick start to try the web app or CLI.
- Ran `.\.venv\Scripts\python.exe -m pytest -q` (86 passed in 9.00 seconds) and `npm --prefix frontend run build` (passed in 2.43 seconds). Manual citation review remains open.

## Answer review, concurrent indexing and new defaults — 2026-12-27

| File | Change |
| --- | --- |
| `docs/citation-review.xlsx` | Added AI evidence notes and answer ratings separately from human inputs. |
| `index/vector_store.py` | Creates an isolated local store for each new snapshot and reads older shared stores. |
| `core/service.py` | Closes the index before publishing the ready status and removes the job-wide lock. |
| `query/search.py` | Serializes Qdrant reads inside the process without locking generation or indexing. |
| `tests/test_index.py` | Pauses indexing and checks that a question about a new or legacy ready snapshot completes. |
| `core/config.py` | Defaults to the tested Gemini and NVIDIA models with hybrid search alone. |
| `.env.example` | Matches the new defaults without storing keys. |
| `tests/test_config.py` | Checks model defaults, example parity and the reranking override. |
| `README.md` | Shortens setup and links to detailed documentation. |
| `docs/BENCHMARKS.md` | Collects benchmark results, review criteria, tradeoffs and reproduction steps. |
| `docs/ARCHITECTURE.md` | Updates the storage and search design and preserves the reference tables. |
| `LICENSE` | Adds the MIT license. |
| `docs/PROGRESS.md` | Records verification and updates the benchmark link. |

### Verification

- Ran `.\.venv\Scripts\python.exe -m pytest -q` (89 passed in 19.97 seconds) and `npm --prefix frontend run build` (passed in 2.30 seconds).
- Replayed all 60 saved questions through search with the example configuration, cached Jina encoder and no LLM calls. All top-eight target ranks matched the saved hybrid results. Hybrid found 55 targets versus 56 with reranking and semantic protection.
- Read the pinned source ranges for all 89 pairs. The AI review marked 56 pairs supported and 47 of 60 answers full. Reopened the workbook and checked source data, verdicts and formulas. Human review and a fresh live answer evaluation with reranking disabled remain open.
- For an existing setup, set `RERANK=false` in the local environment to use the new default. Start the API as described in the README, index another project and ask about a ready snapshot.

## Fresh checkout and live demo — 2026-12-28

- Added a screenshot, recording link and port-conflict instructions to `README.md`.
- Added `docs/demo.png` from the live chat and `docs/demo.mp4` with captions showing indexing, two live questions and a GitHub citation.
- Added a spoken walkthrough and five practice answers to `docs/ARCHITECTURE.md`. Recorded the setup check here in `docs/PROGRESS.md`.

### Fresh setup check

Cloned public commit `3745c4b` into a new directory. Ran the README's uv and npm installation steps with Python 3.12.13, a new virtual environment, a new data directory and the example configuration. Existing provider keys were supplied through process environment variables. Machine-level caches were available, so this did not test an empty model cache.

- `.\.venv\Scripts\python.exe -m pytest -q` passed all 89 tests in 24.78 seconds. `npm --prefix frontend run build` passed in 2.11 seconds.
- The CLI indexed `octocat/Hello-World` and Gemini answered the greeting question with a citation to README line 1. The browser answered the same question using the CLI snapshot.
- Ports 8000 and 5173 were occupied. Used 8011 for Uvicorn and the temporary Vite proxy, and 5174 for the browser. Restored the temporary proxy configuration after recording.
- To repeat the demo, add `https://github.com/octocat/Spoon-Knife`, wait for Indexed, ask “Which image does the page load, and what is its HTML id?” and then “How does the CSS size and center the octocat image?” Open the CSS source link. It opened lines 1–17 at commit `d0dd1f6`. Both replies used Gemini Flash Lite.
- Checked the recorded frames and decoded the 74.67-second MP4. Human grading of the earlier benchmark remains open.

## 2026-12-28 · Explore source in chat

- `api/schemas.py` and `api/routes.py` add opt-in previews, context fields and a streaming endpoint. The default JSON reply keeps the existing link format.
- `core/service.py` shares search and writing stages between clients. `query/llm.py` identifies exhausted providers, `query/answer.py` builds links for matches and claims, and `cli.py` prints matches with `--search-only`.
- `requirements.txt` and `ingest/chunker.py` add JS and TS grammars and named ranges. `index/vector_store.py` reads chunks in file order. `query/search.py` shares snapshot locking. `query/calls.py` resolves follow-ups and finds incoming calls without running repository code.
- `frontend/src/api.js` reads the progress stream. `ChatWindow.jsx` sends one turn of context and offers search only. `SourceList.jsx` and `styles.css` add collapsible numbered previews and caller lookup.
- `tests/test_query.py` checks keyless search. `tests/test_explore.py` covers syntax splitting, stored call sites, context, fallback and streaming. `README.md` and `docs/ARCHITECTURE.md` describe usage and limits.
- `.venv/Scripts/python.exe -m pytest -q` passed 101 tests. `npm --prefix frontend run build` passed. Headless Chrome at 1280 and 390 pixels with simulated API responses checked escaped previews, search mode, context reset and the caller button. No live benchmark rerun.
- To try it, install the updated requirements and restart the API and UI using the README. Select Search only, ask about a function, expand a match and click Find callers. Direct name matching cannot distinguish unrelated methods or trace aliases. A stored graph could reduce repeated scans.

## 2026-12-28 · Live benchmark at a9aa069

- Replayed the 60 independent questions against the four saved Python snapshots with reranking off. The first pass produced 56 cited answers. Each remaining question received one new submission and all four returned citations.
- `README.md` summarizes the comparison. `docs/BENCHMARKS.md` records timing, retrieval and model outcomes, with a link to the previous workbook.
- `docs/citation-review.xlsx` contains the paired answers and ranks. Reopened the export, checked the 60 replies and 87 claim and source pairs against the saved results, and tested the score in memory. To review, open Citation review and follow View lines from row 10. All verdicts remain blank.
- `.venv/Scripts/python.exe -m pytest -q` passed 101 tests. `npm --prefix frontend run build` passed. Manual citation accuracy remains unmeasured.

## 2026-12-28 · Structured replies and citation IDs

- `query/prompt.py` assigns IDs and builds a strict schema for the retrieved chunks. `query/providers/chat.py` sends it to both providers and distinguishes incomplete and truncated output. `query/providers/gemini.py` uses the shared format.
- `query/llm.py` checks field types and classifies failures without recording raw replies. `query/answer.py` resolves only current IDs to saved paths, line ranges and commit links.
- `tests/test_llm.py` checks schema requests and private diagnostics. `tests/test_query.py` covers mapping, order and unknown IDs. `tests/test_explore.py` checks the updated reply format in streamed answers.
- `README.md`, `docs/ARCHITECTURE.md` and `docs/BENCHMARKS.md` describe the changes. `docs/citation-review.xlsx` compares 60 answers and leaves 95 verdicts blank.
- Both live schema probes passed. The live first pass returned 59 cited answers, up from 56. CodeCompass 15 remained search-only after resubmission. The expected method ranked 11th. Manual accuracy remains unmeasured.
- `.venv/Scripts/python.exe -m pytest -q` passed 114 tests. `npm --prefix frontend run build` passed. To try it, ask about a ready snapshot with an answer key configured. Check the resolved line links in chat. No re-indexing is required.

## 2026-12-28 · Chat and source previews

- `core/models.py` and `query/answer.py` keep the verified source positions for each claim. `core/service.py` flags failed or unsupported answers with search matches for retry. `api/routes.py` and `api/schemas.py` expose these details with previews and keep the original default JSON shape.
- In `frontend/src`, `App.jsx` retries repository loading in place and `api.js` reports interrupted streams. Under `components`, `RepoForm.jsx` labels indexing retries, `ChatWindow.jsx` offers four examples and retries the original request, `SourceList.jsx` renders claims and copies answers with links, and `CodePreview.jsx` opens the highlighted range. `styles.css` adapts the panel and controls for narrow screens.
- `README.md` and `docs/ARCHITECTURE.md` describe the UI and preview fields. `tests/test_query.py` checks claim ordering and deduplication. `tests/test_explore.py` checks the stream metadata.
- `.venv/Scripts/python.exe -m pytest -q` passed 114 tests and `npm --prefix frontend run build` passed. Headless Chrome exercised the built UI and FastAPI at 1360, 390 and 320 pixels with saved code and simulated retrieval and model replies. Checked repository retry, sidebar, prompts, waiting stages, copy, source switching, wrapping, dismissal, request retries, search mode and caller requests. Also resized to 880 pixels with a preview open. Physical devices and live LLMs were not tested in this UI check.
- To try it, restart the API and frontend, choose an indexed snapshot, ask a question and click a file under a claim. On a phone, close the preview to return to chat.

## 2027-01-01 · Follow-up demo

- Recorded the production frontend and live API at `b4babde` using the saved CodeCompass Python snapshot at `5ca2694`. Gemini Flash Lite answered the first and third questions. Local caller lookup answered the second.
- Open [the captioned video](demo.mp4) to follow `normalize_url` into `clone_repo` and inspect the commit lookup. The README uses `docs/demo.png` for the caller preview and `docs/demo-commit.png` for the final source range. Updated the walkthrough in `docs/ARCHITECTURE.md`.
- Checked sampled frames and decoded the full 86.67-second H.264 video. The production build passed and all 114 Python tests passed. The recording starts after indexing and has no audio.
