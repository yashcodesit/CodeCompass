# CodeCompass architecture

CodeCompass has two entry points and one shared service. The CLI and the React app use the same snapshot IDs, retrieval settings and citation checks. The evaluation script calls the retrieval components directly to isolate their effect on rank.

```mermaid
flowchart TD
    Web[React] --> Client[api.js] --> API[FastAPI] --> Service[Python service]
    CLI[Terminal] --> Service
    Service --> Clone[Shallow clone] --> Filter[File filters] --> Split[Tree-sitter or lines]
    Split --> Dense[Dense embeddings] --> Store[(Local Qdrant)]
    Split --> BM[BM25] --> Store
    Service <--> Meta[(SQLite snapshots)]
    Service --> Search[Question retrieval]
    Store --> Search --> Fusion[Reciprocal Rank Fusion] --> Rank[Optional MiniLM reranking]
    Rank --> Prompt[Up to eight chunks] --> Primary[Primary provider]
    Primary -->|Failure| Fallback[Fallback provider]
    Primary -->|Claims| Check[Check source ranges]
    Fallback --> Check
    Check --> Result[Answer and commit links]
```

## Local web app

React calls FastAPI through `frontend/src/api.js`. Vite forwards `/api` to Uvicorn on port 8000. The Python service is shared with the CLI. Keys remain on the server.

| Route | Purpose |
| --- | --- |
| `GET /api/repos` | Load existing SQLite snapshots, including CLI indexes. |
| `POST /api/repos` | Check the URL, save a queued snapshot and return HTTP 202 with its ID. A background task starts indexing. |
| `GET /api/repos/{id}` | Read the stage and chunk count while the job runs. |
| `POST /api/repos/{id}/ask` | Require a ready snapshot and return answer text, model name and verified links. |

The UI polls pending jobs every 1.5 seconds. The stages are queued, cloning, indexing, keywords and ready. A failed job can be retried as a new snapshot. The browser remembers the selected ID locally. Chat history lasts until a reload or a new chat. Each question uses its own retrieved evidence.

Run one local Uvicorn worker. A process lock serializes Qdrant access inside the server. Avoid simultaneous CLI operations against the same data directory. Background tasks run in memory. If the server stops during indexing, submit the URL again to start a new job. This app has no user accounts and should stay on loopback.

## Indexing data flow

The CLI and the background task both call `core.service.index_repo`. The web task keeps the ID returned before cloning.

1. Load settings. The default limits are 500,000 bytes per file and 100 lines per chunk.
2. Pass an HTTPS GitHub repository URL and a new folder path to the clone helper. Git downloads a shallow snapshot. The returned record identifies the exact commit.
3. Walk that folder and read eligible files as data. Never import or run the downloaded code.
4. Pass each path and its text to the chunker. Python module code, decorated functions, class summaries and methods get separate ranges. A class summary contains its header and other code outside methods. Nested functions stay with their enclosing function. Other text and unparseable Python use line windows.

5. Save an indexing record in SQLite after cloning. Prefix each chunk with its path and any class and function names. Encode batches with FastEmbed running Jina locally. Selecting Voyage explicitly sends this content to its API.
6. Store each dense vector with the original chunk in Qdrant. Read stored text in batches of 64 and create FastEmbed BM25 vectors in a second collection with matching point IDs. Keep the original names and add component words for snake_case and camelCase identifiers. Qdrant applies inverse document frequency within each snapshot.
7. Save the final chunk count and ready status in SQLite. On a batch error, remove both collections and mark the record failed. The temporary clone is removed when the operation ends. Older snapshots build the keyword collection on first search from their saved chunks. If interrupted, the next search rewrites the incomplete collection using the same IDs.

## Question answering

1. The CLI or API calls `core.service.ask` with a repository ID and question. The service checks for a ready SQLite snapshot and at least one configured provider key.
2. Search asks Qdrant for up to 30 semantic matches and 30 BM25 matches. Reciprocal Rank Fusion adds `1 / (60 + rank)` for each list containing a chunk, starting at rank 1. The top 30 distinct chunks go to a local MiniLM cross-encoder that scores each question and chunk together. With `RERANK=false`, skip that step and keep fusion order. Send at most eight chunks in a single evidence prompt. The store closes before reranking and answer generation.
3. By default, try `gemini-3.8-flash` first. If unavailable, try `nvidia/nemotron-3-ultra-550b-a55b` with the same messages. Skip missing keys. HTTP errors including invalid credentials, unavailable models, rate limits and server errors, network failures, timeouts, truncated replies and unusable JSON trigger fallback. The default HTTP timeout is 60 seconds per operation. Each distinct model gets at most one request. If neither works, return a safe error without provider response bodies.
4. With reranking enabled, search keeps the best semantic match in the first eight results. If absent, it takes slot eight before the prompt is built. The first seven results stay in order. With reranking off, search preserves fusion order.
5. Pydantic parses the same claim structure for both providers. The router tries the next distinct model on an empty claim list or a failed citation check. It reuses the same prompt. If no answer passes, a provider's explicit no-evidence response takes precedence over errors. If both providers give invalid citations, the app reports a validation error without exposing the rejected text.

For diagnostics, enable DEBUG on `query.search` and `query.llm` only. Search lists the dense, keyword, fused and reranked positions of the chunks in final prompt order. A missing position means that chunk was absent from the list. The router logs the provider and a short failure reason. Neither logger includes keys, prompts, model output or source text.

## Retrieval evaluation

Run `python -m eval.run_eval` from the root in the project environment. The script reads `cli.py` and the Python files under `api`, `core`, `index`, `ingest` and `query`. It excludes tests, documentation, frontend files and the evaluation questions from the searchable corpus. The benchmark uses the current working tree, so edits can change the results.

Each question supplies a file and function name. Python's standard library parser finds the definition line without running the source. A missing or ambiguous target stops the run. A hit must match the file and include the definition line, even for line windows that have no function metadata.

1. **Lines** uses consecutive 30-line windows and dense search.
2. **AST** uses Tree-sitter chunks capped at 30 lines with class and function labels where available. Both baselines use the same local Jina model and question vectors.
3. **AST + hybrid** adds BM25 and combines ranks with the application’s fusion function.
4. **AST + hybrid + rerank** reorders those same 30 candidates with MiniLM. The benchmark asks for all 30 ranks. The application still sends only eight chunks to the provider.
5. **Protected semantic** applies the app's last selection step. It moves the top dense hit into eighth place if it was lower or missing, removes duplicates and keeps up to 30 results for scoring.

Each mode has one relevant target per question. Recall@8 is the share found in positions 1–8. Mean reciprocal rank (MRR) averages the inverse of each first matching position through rank 30. A miss contributes zero. A match at rank 9 earns zero for Recall@8 and 1/9 for MRR. Temporary Qdrant stores close before their directories are removed. No LLM runs during scoring.

### Public repository comparison

`python -m eval.run_public` evaluates the three pinned packages in the [README](../README.md#public-repository-benchmark). It reads eligible Python files under each package's `src` directory, normalizes line endings and checks a content digest before loading Jina. Tests, documentation and examples outside that directory never enter the index. The runner only parses text from these checkouts. It neither imports packages from them nor runs their code.

Each repository has 12 labeled questions and its own isolated collections. The runner groups similarly sized chunks to reduce padding during embedding. It uses six CPU threads for Jina by default. The web app and CLI keep two threads. All five strategies share each question vector. MiniLM only reorders the top 30 hybrid candidates. The final selection step can bring back the best dense hit from outside that set.

Compare ranks in pairs for each question. Moving from rank 7 to 2 improves reciprocal rank while leaving Recall@8 unchanged. Moving from rank 9 to 8 improves both. Compare the pooled metrics with each project's results to see whether a change is consistent.

## Files

| File | What it does |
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
| `cli.py` | Runs index and ask commands and prints snapshot details or cited answers. |
| `core/service.py` | Coordinates indexing, retrieval, prompt construction and answer generation. |
| `query/search.py` | Retrieves dense and sparse matches, combines ranks and selects up to eight chunks. |
| `query/rerank.py` | Loads a local cross-encoder on demand and sorts candidates by relevance. |
| `tests/conftest.py` | Supplies offline stopwords for tests using the real BM25 encoder. |
| `tests/test_hybrid.py` | Tests keyword indexing, old snapshots, fusion, reranking and the off switch. |
| `query/prompt.py` | Separates system instructions from the question and untrusted source text. |
| `query/answer.py` | Checks citation ranges and builds GitHub links for either model. |
| `tests/test_query.py` | Checks search, CLI model names, errors and citation validation offline. |
| `query/llm.py` | Tries each configured model once and returns structured claims and the selected model. |
| `query/providers/chat.py` | Sends one authenticated HTTP request with redirects and retries disabled. |
| `query/providers/gemini.py` | Calls the Gemini OpenAI-compatible endpoint in JSON mode. |
| `query/providers/nvidia.py` | Calls NVIDIA chat completions with Nemotron reasoning disabled. |
| `tests/test_llm.py` | Simulates provider failures and checks call order, timeouts, credentials and no retries. |
| `index/embedder.py` | Prepares identifiers and provides Jina or Voyage dense embeddings and FastEmbed BM25. |
| `index/vector_store.py` | Stores, searches and deletes dense and sparse collections and resolves matches to source lines. |
| `index/repo_db.py` | Saves and reads repository metadata and indexing status in SQLite. |
| `tests/test_index.py` | Tests CLI output, multiple batches, persistence, failure cleanup, empty input and mocked Voyage calls. |
| `.gitignore` | Keeps private instructions, secrets, local data and Python caches out of Git. |
| `.env.example` | Shows the settings and leaves key fields blank. |
| `requirements.txt` | Pins direct Python dependencies for ingestion, retrieval, API calls, serving and tests. |
| `eval/questions.json` | Lists natural-language questions and their expected Python files and functions. |
| `eval/run_eval.py` | Builds isolated indexes and prints ranks, Recall@8 and MRR for five strategies. |
| `eval/run_public.py` | Checks the source snapshots and runs paired comparisons per package and overall. |
| `eval/public/requests.json` | Labels 12 questions about HTTP requests, redirects, cookies and responses. |
| `eval/public/flask.json` | Labels 12 questions about web requests, configuration, sessions and templates. |
| `eval/public/packaging.json` | Labels 12 questions about Python package metadata, versions and compatibility. |
| `eval/public/ranks.csv` | Records the first matching rank for each target across the four strategies. |
| `tests/test_eval.py` | Checks labels, line boundaries, scoring, missing results and the five retrieval paths. |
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
| `docs/citation-review.xlsx` | Stores the 60 live responses in Full answers. Citation review links claims to source lines and calculates accuracy from completed verdicts. |
| `README.md` | Explains installation, configuration, usage, measured results and troubleshooting. |

## Design and interview questions

**Why FastAPI and Uvicorn?** FastAPI checks request shapes and publishes interactive API docs. Uvicorn serves the app. [Background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) let the browser receive a snapshot ID while Python continues indexing.

**Why React and Vite?** React separates form, progress, conversation and citation state. The [Vite proxy](https://vite.dev/config/server-options#server-proxy) keeps browser calls on one origin during development. React renders source paths and answers as text, and the backend constructs the links.

**Why combine two searches?** Dense vectors can find related concepts when wording differs. BM25 helps with distinctive names and rare terms. Their scores use different scales, so fusion combines positions. A match near the top of both lists receives two contributions.

**Why rerank only 30 chunks?** A cross-encoder processes the question and each candidate together, which costs more than comparing saved vectors. Limiting the candidate set bounds this work. The default is `Xenova/ms-marco-MiniLM-L-6-v2`. Its first use downloads model files. Both it and `Qdrant/bm25` are supported by [FastEmbed](https://qdrant.github.io/fastembed/examples/Supported_Models/).

**How could retrieval look good while answers are poor?** The correct definition might appear alongside distractors or omit a dependency. The model may misread the evidence. To investigate, check the expected function's rank, inspect the supplied chunks and review each claim against the cited lines. The [measured results](../README.md#tests-and-evaluation) cover retrieval only.

**What would you change for multiple users?** Add authentication, isolate each user's snapshots, put long jobs in a durable queue and move Qdrant to a service. Enforce size and time limits during cloning and apply retention rules to stored code.

**What does citation validation prove?** The cited range was retrieved from this snapshot. CodeCompass builds links from its stored commit and URL-encoded paths. A model can still misinterpret a real source, so readers should check the linked lines.

**Why one HTTP client?** Both [Gemini](https://ai.google.dev/gemini-api/docs/openai) and [NVIDIA](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-ultra-550b-a55b-infer) accept OpenAI-compatible chat messages. A shared transport keeps the request and retry rules consistent. The API key goes in the authorization header.

**What leaves the machine?** Asking can send the question and retrieved code to both configured providers. Jina embeddings stay local by default. If you selected Voyage for embeddings, it also receives the question for embedding. Changing the answer provider does not require re-indexing.

**Why SQLite and Qdrant?** SQLite looks up exact repository IDs and records the model and revision. Qdrant ranks vectors by cosine similarity and returns their source metadata. Both run locally under `DATA_DIR`. Local Qdrant locks its directory, so run one index command at a time.

**Why save the embedding model?** Queries need the same vector space as the documents. The default Jina model runs locally via FastEmbed and produces 768 dimensions. Voyage is an optional hosted alternative. Each indexing run creates a separate snapshot, even for the same URL.

**How much data stays on disk?** The temporary checkout goes away. The index retains eligible source text and vectors in the data directory. Choose a directory outside cloud-synced folders if you want to avoid synchronization. The model cache is separate.

**Why use Python and dataclasses?** Python has bindings for the parser and local search models. Frozen dataclasses make the data passed between steps explicit.

**Why use Git instead of downloading a ZIP?** Git supplies the commit hash. Future links can point to exactly the lines read, even after the default branch changes. A shallow clone reduces history downloads.

**Why use Tree-sitter?** Its syntax tree identifies definitions and decorators without executing Python. Fixed line windows can separate a decorator from its function. Very large definitions still need windows, so each part keeps its name.

**How are line numbers checked?** Tree-sitter counts rows from zero. Chunks count from one and include both endpoints. Tests compare the stored text to the corresponding source lines.

**Why python-dotenv and pytest?** The settings loader reads a local file without changing the process environment. pytest supplies temporary folders and repeatable offline checks.

**What are the limits?** File size checks happen after cloning. Large repositories can still use substantial disk space. Filename filters cannot detect every embedded secret. Minification detection uses filenames and long JavaScript or CSS lines as clues.
