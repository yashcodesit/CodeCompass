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
| `POST /api/repos/{id}/ask` | Require a ready snapshot and return answer text, model name and verified links. Set `preview` to include source text, available function names and each claim’s zero-based indices into `sources`. A provider failure or abstention with matches sets `retryable`. |
| `POST /api/repos/{id}/ask/stream` | Send newline-delimited JSON with `searching`, then `writing` when generating, then a final reply or safe error. |

The UI polls pending jobs every 1.5 seconds. The stages are queued, cloning, indexing, keywords and ready. A failed job can be retried as a new snapshot. The browser remembers the selected ID locally. Retrying a failed question replaces the last reply using its original search mode and context. Each click starts a new submission. The code panel switches to a modal at widths of 1050 pixels or less. Chat history lasts until a reload or a new chat. Each question uses its own retrieved evidence.

Run one local Uvicorn worker. New snapshots get their own Qdrant directory under `DATA_DIR/snapshots/<id>`. The indexer closes the store before marking it ready. Older snapshots still use `DATA_DIR/qdrant`. Searches serialize local database reads, but do not hold the read lock while embedding, reranking or generating an answer. Avoid simultaneous CLI operations against the same data directory. Background tasks run in memory. If the server stops during indexing, submit the URL again to start a new job. This app has no user accounts and should stay on loopback.

## Indexing data flow

The CLI and the background task both call `core.service.index_repo`. The web task keeps the ID returned before cloning.

1. Load settings. The default limits are 500,000 bytes per file and 100 lines per chunk.
2. Pass an HTTPS GitHub repository URL and a new folder path to the clone helper. Git downloads a shallow snapshot. The returned record identifies the exact commit.
3. Walk that folder and read eligible files as data. Never import or run the downloaded code.
4. Pass each path and its text to the chunker. Python module code, decorated functions, class summaries and methods get separate ranges. A class summary contains its header and other code outside methods. Nested functions stay with their enclosing function. JS, JSX, TS and TSX also split named functions, exported declarations, methods and single bindings to arrow functions. Other text and unparseable files use line windows.

5. Save an indexing record in SQLite after cloning. Prefix each chunk with its path and any class and function names. Encode batches with FastEmbed running Jina locally. Selecting Voyage explicitly sends this content to its API.
6. Store each dense vector with the original chunk in Qdrant. Read stored text in batches of 64 and create FastEmbed BM25 vectors in a second collection with matching point IDs. Keep the original names and add component words for snake_case and camelCase identifiers. Qdrant applies inverse document frequency within each snapshot.
7. Save the final chunk count and ready status in SQLite. On a batch error, remove both collections and mark the record failed. The temporary clone is removed when the operation ends. Older snapshots build the keyword collection on first search from their saved chunks. If interrupted, the next search rewrites the incomplete collection using the same IDs.

## Question answering

1. The CLI or API calls `core.service.ask` with a repository ID and question. The service checks for a ready SQLite snapshot before searching. Both endpoints accept `search_only`, `previous` and `symbol`. The browser sends up to 400 characters of the preceding question and 580 of its reply in the same chat. For likely follow-ups, the service adds this context to the question and retrieves fresh evidence. Only the new evidence supplies valid citations.
2. Search asks Qdrant for up to 30 semantic matches and 30 BM25 matches. Reciprocal Rank Fusion adds `1 / (60 + rank)` for each list containing a chunk, starting at rank 1. With `RERANK=true`, the top 30 distinct chunks go to a local MiniLM cross-encoder that scores each question and chunk together. With the default `RERANK=false`, skip that step and keep fusion order. Send at most eight chunks in a single evidence prompt. The store closes before reranking and answer generation.
3. By default, try `gemini-3.5-flash-lite` first. If unavailable, try `nvidia/nemotron-3.5-super-vl-120b-a12b` with the same messages. Skip missing keys. HTTP errors including invalid credentials, unavailable models, rate limits and server errors, network failures, timeouts, truncated replies and unusable JSON trigger fallback. The default HTTP timeout is 60 seconds per operation. Each distinct model gets at most one request. With no keys or `search_only=true` the service skips generation. With default Jina, retrieval stays local. Voyage sends queries to its embedding API if selected.
4. With reranking enabled, search keeps the best semantic match in the first eight results. If absent, it takes slot eight before the prompt is built. The first seven results stay in order. With reranking off, search preserves fusion order.
5. Both providers receive the same strict JSON schema with the allowed chunk IDs for this question. Pydantic checks the returned fields and types. The server independently verifies every citation ID. The router tries the next distinct model on an empty claim list or a failed citation check. It reuses the same prompt. If no answer passes, a provider's explicit no-evidence response takes precedence over errors. On failure or abstention the app displays a reason and search matches without a model name. React renders the saved lines as text and keeps the commit links.

### Incoming calls

For “What calls login_user?” the service bypasses embeddings and answer models. It scans stored chunks in insertion order, restores each file with gaps for skipped blank lines and parses candidate files with Tree-sitter. Each call expression gives an edge from the enclosing function or module to the final name of the callee. The first eight distinct caller, path and line combinations include previews with up to two lines either side. No source runs. Existing snapshots work without new vectors.

Names can collide across classes or files. The lookup skips unparseable files and does not resolve imports, aliases, callbacks or runtime dispatch. Large snapshots may take longer because each lookup scans the snapshot under the shared read lock. For an ambiguous follow-up, name the function or use **Find callers** inside a preview.

For diagnostics, enable DEBUG on `query.search` and `query.llm` only. Search lists the dense, keyword, fused and reranked positions of the chunks in final prompt order. A missing position means that chunk was absent from the list. The router logs the provider and a fixed failure category. Diagnostics distinguish malformed provider JSON, missing or mistyped fields, truncated output, malformed answer JSON, unexpected fields, unknown citation IDs and empty answers. Neither logger includes keys, prompts, model output or source text.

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

`python -m eval.run_public` evaluates the three pinned packages in the [benchmark guide](BENCHMARKS.md#public-repository-benchmark). It reads eligible Python files under each package's `src` directory, normalizes line endings and checks a content digest before loading Jina. Tests, documentation and examples outside that directory never enter the index. The runner only parses text from these checkouts. It neither imports packages from them nor runs their code.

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
| `frontend/src/components/SourceList.jsx` | Groups verified sources under each claim, copies answers with links and offers retry. |
| `frontend/src/components/CodePreview.jsx` | Displays the selected range with numbered lines, wrapping, GitHub and caller lookup. |
| `frontend/src/styles.css` | Styles the desktop workspace and collapsible mobile menu. |
| `tests/test_api.py` | Exercises background jobs, input validation, errors and public answer fields. |
| `cli.py` | Runs index and ask commands and prints snapshot details or cited answers. |
| `core/service.py` | Coordinates indexing, retrieval, prompt construction and answer generation. |
| `query/search.py` | Retrieves dense and sparse matches, combines ranks and selects up to eight chunks. |
| `query/rerank.py` | Loads a local cross-encoder on demand and sorts candidates by relevance. |
| `tests/conftest.py` | Supplies offline stopwords for tests using the real BM25 encoder. |
| `tests/test_hybrid.py` | Tests keyword indexing, old snapshots, fusion, reranking and the off switch. |
| `query/calls.py` | Recognizes follow-ups and finds direct callers from saved source. |
| `tests/test_explore.py` | Checks frontend language splitting, call edges, follow-up context, previews, progress and outages. |
| `query/prompt.py` | Assigns chunk IDs, builds the shared JSON schema and separates instructions from untrusted evidence. |
| `query/answer.py` | Checks chunk IDs and builds file ranges and GitHub links for either model. |
| `tests/test_query.py` | Checks search, CLI model names, errors and citation validation offline. |
| `query/llm.py` | Tries each configured model once and returns structured claims and the selected model. |
| `query/providers/chat.py` | Sends one authenticated HTTP request with redirects and retries disabled. |
| `query/providers/gemini.py` | Calls the Gemini OpenAI-compatible endpoint through the shared transport. |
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
| `LICENSE` | Gives the MIT license terms. |
| `docs/BENCHMARKS.md` | Records search comparisons, source revisions, citation assessments and reproduction steps. |
| `docs/PROGRESS.md` | Records changes, commands, test outcomes and remaining work. |
| `docs/citation-review.xlsx` | Stores the 60 live responses in Full answers. Citation review links claims to source lines and calculates accuracy from completed verdicts. |
| `README.md` | Explains installation, configuration, usage, measured results and troubleshooting. |
| `docs/demo.png` | Shows both live answers and the links to HTML and CSS in the README. |
| `docs/demo.mp4` | Shows indexing, two questions and verification on GitHub in a captioned recording. |

## Design and interview questions

### A short walkthrough

“I built CodeCompass for the moment when I know what a project does but have no idea which file to open. I paste a public GitHub URL and it indexes one commit locally. In the [demo](demo.mp4), I ask which image the page uses. The answer gives me its HTML ID, so I use that ID in a second question about styling. I can click the citation and check the CSS at the same commit.”

### Five questions to practise

**Why split by function?** A function usually keeps the inputs, decisions and return value together. A fixed window might separate the condition from the return or mix in a different function. Tree-sitter gives us boundaries and line numbers for Python. Long functions still split, so sometimes the answer is in a later chunk even when the definition is missing.

**Why use both BM25 and embeddings?** A search for `octocat` benefits from matching a distinctive identifier. A question about “newest first” can match `ORDER BY rowid DESC` by meaning even with no shared words. The two searches catch different kinds of matches.

**What does reciprocal rank fusion do?** Each list adds `1 / (60 + rank)` for each chunk it finds. A chunk ranked second and fifth gets `1/62 + 1/65`, about 0.0315. A chunk ranked first in only one list gets `1/61`, about 0.0164. This lets us combine lists without comparing unlike scores. It can also bury a strong result found by only one search.

**Why leave reranking off?** MiniLM reads each question and candidate together. It helped Flask and Packaging, but on Requests two first-place hits fell to seventh. Across 36 public questions the top-eight hit count stayed at 34 while MRR fell from 0.769 to 0.725 with MiniLM alone. The drop on Requests outweighed the other gains. We haven't isolated why the model preferred those passages. The [60-question comparison](BENCHMARKS.md#choosing-the-default) shows why the option is still useful.

**What happens when a model fails?** Each distinct model gets one attempt. If Gemini times out, returns unusable output, reports no evidence or cites a range we didn't send, NVIDIA gets the same prompt and checks. If neither produces a valid answer, we explain why and show search matches. A valid link only proves the lines were retrieved. The reader still needs to check the claim.

### Other design choices

**Why FastAPI and Uvicorn?** FastAPI checks request shapes and publishes interactive API docs. Uvicorn serves the app. [Background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) let the browser receive a snapshot ID while Python continues indexing.

**Why React and Vite?** React separates form, progress, conversation and citation state. The [Vite proxy](https://vite.dev/config/server-options#server-proxy) keeps browser calls on one origin during development. React renders source paths and answers as text, and the backend constructs the links.

**Why rerank only 30 chunks?** A cross-encoder processes the question and each candidate together, which costs more than comparing saved vectors. Limiting the candidate set bounds this work. When enabled, reranking uses `Xenova/ms-marco-MiniLM-L-6-v2`. Its first use downloads model files. Both it and `Qdrant/bm25` are supported by [FastEmbed](https://qdrant.github.io/fastembed/examples/Supported_Models/).

**How could retrieval look good while answers are poor?** The correct definition might appear alongside distractors or omit a dependency. The model may misread the evidence. To investigate, check the expected function's rank, inspect the supplied chunks and review each claim against the cited lines. The [benchmark guide](BENCHMARKS.md) separates answer quality from retrieval.

**What would you change for multiple users?** Add authentication, isolate each user's snapshots, put long jobs in a durable queue and move Qdrant to a service. Enforce size and time limits during cloning and apply retention rules to stored code.

**What does citation validation prove?** The cited range was retrieved from this snapshot. CodeCompass builds links from its stored commit and URL-encoded paths. A model can still misinterpret a real source, so readers should check the linked lines.

**Why one HTTP client?** Both [Gemini](https://ai.google.dev/gemini-api/docs/openai) and [NVIDIA](https://docs.api.nvidia.com/nim/reference/llm-apis) accept OpenAI-compatible chat messages. A shared transport keeps the request and retry rules consistent. The API key goes in the authorization header.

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

## Settings

Environment variables override the root `.env` file. Keep the embedding model used to build each snapshot. Changing the answer model or reranking switch requires no new index.

| Setting | Default | Effect |
| --- | --- | --- |
| `DATA_DIR` | `.data` | Folder for SQLite and Qdrant. Relative paths start beside the settings file. |
| `PRIMARY_PROVIDER`, `PRIMARY_MODEL` | `gemini`, `gemini-3.5-flash-lite` | First provider and model to try. |
| `FALLBACK_PROVIDER`, `FALLBACK_MODEL` | `nvidia`, `nvidia/nemotron-3.5-super-vl-120b-a12b` | Second provider and model to try. |
| `GEMINI_API_KEY`, `NVIDIA_API_KEY` | Blank | Each key is used only by its provider. A missing key skips that provider. |
| `LLM_TIMEOUT_SECONDS` | 60 | Positive HTTP timeout per operation. The whole question can take longer. |
| `EMBEDDING_MODEL` | `jinaai/jina-embeddings-v2-base-code` | Use local Jina or hosted Voyage. |
| `VOYAGE_API_KEY` | Blank | Required when selecting `voyage-code-4`. |
| `RERANK` | `false` | Set to `true` for MiniLM and top semantic protection. |
| `MAX_FILE_BYTES` | 500000 | Skip larger files after cloning. |
| `MAX_CHUNK_LINES` | 100 | Maximum lines per application chunk. Benchmarks fix their own cap at 30. |

## Tech stack

**Interface** · React, Vite and FastAPI

**Local search** · Tree-sitter, FastEmbed, Qdrant and SQLite

**Hosted answers** · Gemini with NVIDIA fallback over HTTPX

<details>
<summary><strong>Versions, design choices and source files</strong></summary>

Versions come from the checked-in dependency files and the local run. The tested setup used npm 11.7.0 alongside Node.js 24.16.0. The last column gives a representative file.

| Tool | Version | What it does | Why it fits | File |
| --- | --- | --- | --- | --- |
| Python | 3.12.13 tested | Runs the backend, CLI and benchmarks | All three reuse the same functions and types | `core/service.py` |
| Git | 2.52.0.windows.1 tested | Downloads a shallow snapshot | Gives each citation a stable revision | `ingest/clone.py` |
| uv | 0.11.19 tested | Installs Python packages | Creates a separate project environment | `requirements.txt` |
| python-dotenv | 1.2.5 | Reads local settings | Keeps keys outside the source files | `core/config.py` |
| Tree-sitter | 0.27.0 | Parses source into a syntax tree | Finds boundaries without running source | `ingest/chunker.py` |
| tree-sitter-javascript | 0.25.0 | Parses JS and JSX | Finds exports, functions and calls | `ingest/chunker.py` |
| tree-sitter-typescript | 0.23.2 | Parses TS and TSX | Handles typed declarations and JSX | `ingest/chunker.py` |
| tree-sitter-python | 0.25.0 | Supplies the Python grammar | Identifies classes, functions and decorators | `ingest/chunker.py` |
| FastEmbed | 0.10.0 | Runs Jina, BM25 and MiniLM | One local library handles three model tasks | `index/embedder.py`, `query/rerank.py` |
| voyageai | 0.6.1 | Calls the optional hosted embedding model | Offers a hosted alternative to local inference | `index/embedder.py` |
| qdrant-client | 1.21.0 | Stores and searches dense and sparse vectors | Supports local collections with source metadata | `index/vector_store.py` |
| SQLite | 3.53.1 tested | Persists snapshot records | Looks up IDs and status without a database server | `index/repo_db.py` |
| HTTPX | 0.29.0 | Sends chat requests | Both providers accept the same message format and retry policy | `query/providers/chat.py` |
| Pydantic | 2.14.4 | Checks API shapes and model output | Separates claim text from citation lists | `api/schemas.py`, `query/llm.py` |
| FastAPI | 0.168.5 | Exposes HTTP routes and schedules indexing | Lets the browser poll while work continues | `api/routes.py` |
| Uvicorn | 0.58.0 | Serves the FastAPI app | Runs the Python web server locally | `api/main.py` |
| Node.js and npm | 24.16.0 and 11.7.0 tested | Run frontend scripts and install dependencies | Reproduce the locked browser build | `frontend/package-lock.json` |
| React and React DOM | 19.3.1 each | Render chat, forms and status | Keep per-snapshot UI state in components | `frontend/src/main.jsx`, `frontend/src/App.jsx` |
| Vite and @vitejs/plugin-react | 8.4.6 and 6.4.0 | Serve and build React | Forward development API requests to Python | `frontend/vite.config.js` |
| lucide-react | 1.96.0 | Draws interface icons | Provides reusable icons as React components | `frontend/src/components/ChatWindow.jsx` |
| Plain CSS | No package version | Styles the interface | Supports a compact mobile menu without a CSS framework | `frontend/src/styles.css` |
| pytest | 9.2.0 | Runs automated tests | Provides fixtures, temporary folders and repeatable checks | `tests/conftest.py` |

</details>

## How the code is searched

### Chunking

A chunk is a piece of source text with its path, first line and last line. Both ends count, and the first line is 1. For Python and Python stub files, Tree-sitter separates module code, functions, methods and class sections. A class section contains the header or code outside methods. It contains the source text itself.

Decorators stay with their definition. Nested functions remain inside the enclosing function. Long sections split at the configured line limit and keep their names. If parsing fails or the file is another text format, the app uses consecutive line windows. It skips blank windows.

### Hybrid search and reranking

The dense encoder sees the path, available class and function names, and chunk text. This helps match a description to code with different wording. BM25 also sees words split out of names such as `verifyAccessToken` and `parse_invoice`. That helps match individual words while retaining the original names.

The two searches use different score scales. CodeCompass combines their positions instead of adding the raw scores. MiniLM can then read each question and candidate together and change their order. It cannot recover a target missing from the fused candidate set. With fewer than two candidates, the app skips the model call.

With reranking enabled, the app keeps the strongest semantic match in the prompt. If MiniLM left it outside the first eight, it moves into slot eight and the previous eighth result drops out of the prompt. This can recover code that uses different words from the question. It can also displace a useful result. With `RERANK=false`, the app keeps the first eight fused results unchanged.

### Citations

Each question gets a fresh mapping from `C1` through at most `C8` in retrieval order. The model sees the ID, file path and source text. The shared `json_schema` response format requires each claim to include text and at least one ID from that mapping. An empty claim list means the model found no evidence.

Python also checks each ID locally. It rejects empty claims, inline URLs, embedded line ranges and IDs outside the current evidence. It replaces valid IDs with `path:start-end` labels and builds GitHub links from the stored commit and URL-encoded path. Duplicate sources appear once. A valid ID can still refer to irrelevant evidence, so citation support requires review.

These checks establish that the cited range was retrieved. Only a reader can decide whether those lines support the claim in the [manual review](BENCHMARKS.md#manual-citation-review).

## How the math works

<details>
<summary><strong>Cosine similarity, BM25, rank fusion and evaluation metrics</strong></summary>

| Calculation | Rule | Meaning |
| --- | --- | --- |
| Dense similarity | `cosine(q,d) = dot(q,d) / (length(q) × length(d))` | Compare the directions of the question vector and chunk vector. Higher scores rank first. |
| Keyword rarity | `IDF = ln(1 + (N − df + 0.5) / (df + 0.5))` | Qdrant counts all chunks in the snapshot as N. A term found in fewer chunks (df) gets more weight. |
| BM25 | `sum(IDF × f × 2.2 / (f + 1.2 × (0.25 + 0.75 × L / 256)))` | Sum over distinct processed query terms. f is how often a term appears in the chunk. L is its processed token count. Repetition helps less with each occurrence. |
| Reciprocal rank fusion | `score = sum(1 / (60 + rank))` | Add one contribution per list containing the chunk. Ranks start at 1. A missing chunk earns zero from that list. |
| Reranking | Sort by MiniLM score, highest first, then keep the top semantic hit in the first eight | Insert it once at position 8 if missing, shift later hits down and keep at most 30 for evaluation. |
| Recall@8 | `questions with the target in the first 8 / all questions` | Each benchmark question has one labeled target. |
| Mean reciprocal rank (MRR) | `sum(1 / first matching rank) / all questions` | The evaluator checks up to 30 positions. A miss contributes zero. |
| Manual citation accuracy | `supported pairs / reviewed pairs` | A pair is one claim and one cited range. No completed reviews means **not measured**. |

The BM25 constants come from the installed FastEmbed defaults. The reference length is 256 tokens. It stays fixed across repositories. Qdrant supplies the rarity term. For fusion, a result ranked second and fifth gets `1/62 + 1/65`. For evaluation, a target at rank 9 contributes `1/9` to reciprocal rank and misses the top-eight cutoff.

</details>

## Challenges, limitations and future work

| Current challenge | How the project handles it | Remaining limit or planned change |
| --- | --- | --- |
| Repository contents change | Links use the indexed commit. | The snapshot stays fixed. Index again to see later changes. |
| Very large repositories | The app shallow-clones and skips large individual files. | Filtering happens after cloning. There is no whole-repository size limit. |
| Code in other languages | Readable files can still be searched by line range. | Python, JavaScript and TypeScript have syntax-aware splitting. More grammars are future work. |
| Untrusted content | Cloned code is read as text. The prompt treats repository instructions as data. | A model can still misread code or follow misleading text. Review the cited lines. |
| Sensitive content | Filters skip common environment files. Keys stay in Python. | Filters cannot detect every secret in eligible code. Use only repositories you can share with the configured providers. |
| Local storage and parallel work | New snapshots use separate directories. Queries share a read lock. | Run a single API worker on loopback. Accounts, a durable queue and multi-user storage are planned. |
| Interrupted or failed jobs | The UI shows failed jobs and allows another attempt. | Restarting the backend can leave an unfinished record. Submit the URL again. |
| Model availability | The router reports separate provider errors and can try the fallback. | A listed model may still be unavailable to your account. Check keys, quotas and model access. |
| Chat continuity | Messages stay visible while switching snapshots in one tab. | Reloading clears the transcript. Context covers one previous turn. Persistent history is planned. |

For a failed clone, check that Git is on PATH and the URL is a public, nonempty repository root. If the browser cannot reach the API, check port 8000 and the Vite proxy. A static frontend build needs its own `/api` proxy.
