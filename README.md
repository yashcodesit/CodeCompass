<h1 align="center">🧭 CodeCompass</h1>

<p align="center"><strong>Ask a question about a public GitHub repository. Jump to the exact lines behind the answer.</strong></p>

<p align="center">
  <a href="#windows-powershell-setup">Quick start</a> ·
  <a href="#features">Features</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#live-benchmark-results">Benchmarks</a> ·
  <a href="#manual-citation-review">Review citations</a>
</p>

---

You know what a project does, but you don't know which file to open. Paste its GitHub URL into CodeCompass and ask in plain English. The app searches by meaning and keyword, then links each cited answer to the commit you indexed. Use the **React chat** or run the same search from the **Python CLI**.

## Example from a live run

> **Where is the snapshot history sorted newest first?**
>
> The snapshot history is sorted newest first using `ORDER BY rowid DESC`.
>
> [`index/repo_db.py` · lines 37–42 ↗](https://github.com/yashcodesit/CodeCompass/blob/5ca26940e78d47ebbbe0b374270ecf13f26df981/index/repo_db.py#L37-L42) · Gemini `gemini-3.5-flash-lite`

| [Retrieval](#what-changed-in-retrieval) | [Live answers](#live-benchmark-results) | [Automated checks](#hello-world-timing-and-automated-checks) |
| :--- | :--- | :--- |
| **56/60** targets in the first eight results | **59/60** cited on the first pass, **60/60** after one resubmission | **86** Python tests passed · Frontend build passed |

Citation accuracy is **not measured**. The [review workbook](docs/citation-review.xlsx) contains the responses, source links and blank verdicts.

## Windows PowerShell setup

**Prerequisites** · Git and Python 3.12 for the CLI, plus Node.js and npm for the web app. The commands below use uv. A pip alternative is included.

[Tool versions](#tech-stack) · [Model settings](#settings) · [Terminal commands](#4-use-the-terminal-instead) · [Troubleshooting](#challenges-limitations-and-future-work)

### 1. Install dependencies

If you already have a checkout, open PowerShell at its root and skip the first block.

```powershell
git clone https://github.com/yashcodesit/CodeCompass.git
Set-Location CodeCompass
```

For a fresh setup, create a virtual environment and install the pinned packages. The last line preserves any existing settings.

```powershell
uv venv --python 3.12 .venv
uv pip install -r requirements.txt
npm --prefix frontend ci  # Skip for CLI-only use
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

With the Python launcher and pip, the first two commands can instead be `py -3.12 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. No activation, Docker or separate database server is needed.

### 2. Choose models and set keys

Open `.env` in the project root. Set `GEMINI_API_KEY` or `NVIDIA_API_KEY` for live answers. Set both to enable fallback. Local Jina indexing and retrieval tests work without keys. The first run may download model files.

> [!TIP]
> The live benchmark used `PRIMARY_MODEL=gemini-3.5-flash-lite` and `FALLBACK_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b`. These differ from the defaults in [`.env.example`](.env.example). Choose models available to your account.

<details>
<summary><strong>Compare the models and see a complete .env example</strong></summary>

| Role | Default in the code and example file | What was tested |
| --- | --- | --- |
| Dense embeddings | `jinaai/jina-embeddings-v2-base-code` | Local Jina returned 768 values per vector. It was used for the retrieval runs. |
| Optional embeddings | `voyage-code-4` | Mocked provider tests only. Live performance was not measured. |
| Keywords | `Qdrant/bm25` | Local sparse vectors with Qdrant term weights. |
| Reranking | `Xenova/ms-marco-MiniLM-L-6-v2` | Local scoring of the same hybrid candidates used in the paired comparison. |
| Primary LLM | Gemini `gemini-3.8-flash` | The default returned HTTP 503 in a previous run. `gemini-3.5-flash-lite` answered the timed Hello-World question. |
| Fallback LLM | NVIDIA `nvidia/nemotron-3-ultra-550b-a55b` | The default returned HTTP 404 for the test account. `nvidia/nemotron-3.5-super-vl-120b-a12b` answered a separate live test with Gemini disabled. |

The following example uses the model IDs that worked in the live checks. The [tracked example](.env.example) retains the project defaults. Access depends on the account and provider.

```dotenv
DATA_DIR=.data
PRIMARY_PROVIDER=gemini
PRIMARY_MODEL=gemini-3.5-flash-lite
FALLBACK_PROVIDER=nvidia
FALLBACK_MODEL=nvidia/nemotron-3.5-super-vl-120b-a12b
GEMINI_API_KEY=
NVIDIA_API_KEY=
LLM_TIMEOUT_SECONDS=60
EMBEDDING_MODEL=jinaai/jina-embeddings-v2-base-code
VOYAGE_API_KEY=
RERANK=true
MAX_FILE_BYTES=500000
MAX_CHUNK_LINES=100
```

</details>

### Settings

<details>
<summary><strong>Environment variables, defaults and limits</strong></summary>

Environment variables override the root `.env` file. Keep the embedding model used to build each snapshot. Changing the answer model or reranking switch requires no new index.

| Setting | Default | Effect |
| --- | --- | --- |
| `DATA_DIR` | `.data` | Folder for SQLite and Qdrant. Relative paths start beside the settings file. |
| `PRIMARY_PROVIDER`, `PRIMARY_MODEL` | `gemini`, `gemini-3.8-flash` | First provider and model to try. |
| `FALLBACK_PROVIDER`, `FALLBACK_MODEL` | `nvidia`, `nvidia/nemotron-3-ultra-550b-a55b` | Second provider and model to try. |
| `GEMINI_API_KEY`, `NVIDIA_API_KEY` | Blank | Each key is used only by its provider. A missing key skips that provider. |
| `LLM_TIMEOUT_SECONDS` | 60 | Positive HTTP timeout per operation. The whole question can take longer. |
| `EMBEDDING_MODEL` | `jinaai/jina-embeddings-v2-base-code` | Use local Jina or hosted Voyage. |
| `VOYAGE_API_KEY` | Blank | Required when selecting `voyage-code-4`. |
| `RERANK` | `true` | Set to `false` to keep the fused ranking. |
| `MAX_FILE_BYTES` | 500000 | Skip larger files after cloning. |
| `MAX_CHUNK_LINES` | 100 | Maximum lines per application chunk. Benchmarks fix their own cap at 30. |

</details>

> [!IMPORTANT]
> Keep keys in your local `.env` and out of Git and frontend code. Live questions can send the question and selected code to both answer providers. Voyage also receives code and questions when used for embeddings. Providers may charge for these requests. The local index retains source text. Choose a folder outside cloud sync if needed.

### 3. Start the web app

Start a single backend worker from the project root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Open a second PowerShell terminal at the same root.

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open [CodeCompass](http://127.0.0.1:5173), select **Add repository**, paste `https://github.com/octocat/Hello-World` and select **Index repository**. When the status says **Indexed**, ask **What greeting is in the README?** The menu lists previous snapshots. Use Ctrl+C in each terminal to stop the servers.

### 4. Use the terminal instead

```powershell
.\.venv\Scripts\python.exe cli.py index https://github.com/octocat/Hello-World
$repoId = Read-Host "Paste the full repository ID printed above"
.\.venv\Scripts\python.exe cli.py ask $repoId "What greeting is in the README?"
```

Avoid running CLI searches or indexing while the server is using the same Qdrant directory. The CLI waits for indexing to finish before printing the snapshot ID.

## Features

| Status | Feature | What you can do |
| --- | --- | --- |
| ✅ Done | Public repository indexing | Enter a GitHub HTTPS URL. See the current stage, processed chunk count and any failure. |
| ✅ Done | Saved snapshots | Reopen a previous index or index the same project again at a new commit. |
| ✅ Done | Python parsing | Find functions, methods, class information and module code with line numbers. Other readable files use line windows. |
| ✅ Done | Hybrid search | Combine semantic matches with exact terms and identifier parts. Turn local reranking on or off. |
| ✅ Done | Answers with sources | See the answering model, claim text and verified file ranges. Open each range on GitHub. |
| ✅ Done | Provider fallback | Try a second configured provider when the first cannot return a usable response. |
| ✅ Done | Web app and CLI | Use the same stored indexes from either interface. Each question stands alone. |
| ✅ Done | Retrieval evaluation | Compare five search strategies on this project and three public packages. |
| ✅ Done | Manual review sheet | Record whether individual source ranges support the claims that cite them. |
| ◻️ Planned | Persistent conversations | Keep chat history after reload and use earlier turns in follow-up questions. |
| ◻️ Planned | Durable indexing jobs | Resume interrupted work after a server restart. |
| ◻️ Planned | Multi-user access | Add accounts, separate users' data and control storage and request limits. |

Planned items are future work. They have no release date.

## Architecture

The browser and CLI share one Python service. Indexing stores a snapshot locally. Each question searches that snapshot and sends selected chunks to the configured answer provider.

[Search details](#how-the-code-is-searched) · [Scoring formulas](#how-the-math-works) · [File map](#folder-structure) · [Design notes](docs/ARCHITECTURE.md)

```mermaid
flowchart TD
    Web[React chat] --> API[FastAPI]
    API --> S[Python service]
    CLI[CLI] --> S
    S -->|Index| C[Clone, filter and split files]
    C --> DB[(SQLite · snapshot status)]
    C --> E[Jina embeddings + BM25]
    E --> Q[(Qdrant · chunks and vectors)]
    S -->|Ask| H[Hybrid search]
    DB --> H
    Q --> H
    H --> R[Rank fusion + optional MiniLM]
    R -->|Up to 8 chunks| L[Primary model]
    L --> V{Valid cited answer?}
    V -->|Yes| A[Answer + GitHub links]
    V -->|No, fallback available| F[Fallback model]
    F --> V
    V -->|No attempts left| N[No evidence or provider error]
    classDef local fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef model fill:#ede9fe,stroke:#7c3aed,color:#4c1d95
    classDef answer fill:#dcfce7,stroke:#16a34a,color:#14532d
    class DB,Q local
    class L,F model
    class A answer
```

### Indexing flow

1. React submits a URL through `api.js`. FastAPI asks the shared service to validate it, save a queued record and start a background task. The browser receives a snapshot ID immediately and polls every 1.5 seconds. The CLI calls the same indexing function directly.
2. The service accepts HTTPS repository roots on `github.com`. Git clones one revision into a temporary directory. The app records the commit hash and treats cloned files as data. It never runs the cloned project.
3. File filters skip symlinks, common dependency and build folders, lockfiles, environment files, binary data, unreadable UTF-8 and oversized files. The chunker keeps each path and its original line numbers.
4. The service embeds batches of eight chunks and stores their vectors and source text in Qdrant. It then reads stored chunks in batches of 64 and builds a companion BM25 collection with matching IDs.
5. SQLite records the URL, revision, embedding model, status and chunk count. The web stages are `queued`, `cloning`, `indexing`, `keywords` and `ready`. Failed jobs show `failed`. The temporary clone is removed. A new indexing request creates a separate snapshot.

### Question flow

1. The service checks the question, snapshot status, provider credentials and embedding model. Each request uses its own question. Earlier chat messages are not part of the prompt.
2. The search code embeds the question and gets up to 30 semantic and 30 keyword hits from the selected snapshot. It merges the rankings, optionally reranks the top 30, then keeps up to eight chunks.
3. The prompt passes the question, source text and exact citation labels as JSON. Separate instructions tell the model to treat repository text as untrusted data and answer only from the supplied evidence.
4. The router tries each distinct model at most once. Missing keys, timeouts, network failures, HTTP errors, incomplete messages or unusable JSON can trigger fallback. If both fail, the app reports a reason for each without returning raw response bodies.
5. Each provider must return claims with valid citations. An empty claim list or rejected citation triggers fallback with the same evidence. If neither provider produces a valid answer but one explicitly found no evidence, the app shows that response without links. Otherwise it reports the provider errors.

### HTTP API

[Interactive API docs](http://127.0.0.1:8000/docs) are available while Uvicorn runs.

| Route | Request | Result |
| --- | --- | --- |
| `POST /api/repos` | `{"url":"https://github.com/octocat/Hello-World"}` | HTTP 202 with a queued snapshot and ID. |
| `GET /api/repos` | No body | Saved snapshots, including CLI indexes. |
| `GET /api/repos/{id}` | Snapshot ID in the URL | Current stage, commit and chunk count. |
| `POST /api/repos/{id}/ask` | `{"question":"What greeting is in the README?"}` | Answer text, model and source ranges with URLs. |

The API trims inputs and caps URLs at 256 characters and questions at 4,000. It returns 404 for an unknown snapshot, 409 when the index is not ready and 422 for invalid input.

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

Each claim needs at least one exact `path:start-end` label from the retrieved chunks. The validator rejects an answer if a claim is empty, lacks citations, includes an inline URL or line range, or cites an unknown label. It builds links itself using the recorded commit and URL-encoded path, then removes duplicate sources. React renders the answer as text.

These checks establish that the cited range was retrieved. Only a reader can decide whether those lines support the claim in the [manual review](#manual-citation-review).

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

## Tests and evaluation

### Run conditions

The runs below took place on **December 27, 2026**, local time. The test machine reported Windows 11, an Intel Core i5-13500H with 12 cores and 16 logical processors, and 15.7 GiB of physical memory. These hardware details were read during the timing run on the same machine. The earlier retrieval runs did not record separate hardware logs. The public evaluation used six Jina CPU threads. The single-project evaluation used two.

The original CodeCompass self-benchmark used [`2b8fe80`](https://github.com/yashcodesit/CodeCompass/commit/2b8fe806a5c2f26cecb3beba363d974f13426982). The public retrieval benchmark and Hello-World timing run used [`5ca2694`](https://github.com/yashcodesit/CodeCompass/commit/5ca26940e78d47ebbbe0b374270ecf13f26df981). The updated live benchmark, Python tests and frontend build used [`132a585`](https://github.com/yashcodesit/CodeCompass/commit/132a585c9649c64978b9b5b4e5c2e1269d2c01a7).

### Live benchmark results

**All 60 final responses included citations.** The first pass produced 59 cited answers. On CodeCompass question 11, Gemini cited an unknown range and NVIDIA returned an invalid response format. A separate submission succeeded with Gemini. Each model was tried at most once per submission. The [previous run](https://github.com/yashcodesit/CodeCompass/tree/0f094183f53ebdf954c36834a36988eb3581ba19) had 58 cited responses after one resubmission.

**Citation accuracy is not measured.** The [Excel workbook](docs/citation-review.xlsx) contains all final responses and 89 claim and source pairs with blank verdicts. Four questions received citations even though the expected function was outside the first eight results. Review the lines to judge whether they support each claim.

| Indexed revision | Questions | Cited responses | Gemini | NVIDIA fallback | Claim and source pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Requests](https://github.com/psf/requests/tree/411597aec6a58dd07c89e27edfd3c092fc5a9cb8) | 12 | 12 | 12 | 0 | 15 |
| [Flask](https://github.com/pallets/flask/tree/49943b5a94413a530761350f04e896f76e8d620e) | 12 | 12 | 12 | 0 | 23 |
| [Packaging](https://github.com/pypa/packaging/tree/219904a1428b96bf7031d11738dc45b42c241b2b) | 12 | 12 | 12 | 0 | 21 |
| [CodeCompass](https://github.com/yashcodesit/CodeCompass/tree/5ca26940e78d47ebbbe0b374270ecf13f26df981) | 24 | 24 | 19 | 5 | 30 |
| **Total** | **60** | **60** | **55** | **5** | **89** |

The FastAPI ask route processed the same questions against the same four saved Python indexes. Each used a 30-line chunk limit, Jina embeddings, hybrid search and MiniLM reranking. Gemini `gemini-3.5-flash-lite` answered first when possible. NVIDIA `nvidia/nemotron-3.5-super-vl-120b-a12b` answered five times after two empty claim lists, two HTTP 503 errors and one unknown citation. Live results can vary between calls. Indexing and response times for this batch were **not measured**.

#### What changed in retrieval?

For each question we scored the same ranked list before and after protecting the top semantic hit. Each question has equal weight. Ranks through 30 count toward MRR. Only eight chunks reach the model.

| Repository | Top-8 hits before | Top-8 hits after | MRR before | MRR after |
| --- | ---: | ---: | ---: | ---: |
| Requests | 12/12 | 12/12 | 0.7321 | 0.7321 |
| Flask | 12/12 | 12/12 | 0.7847 | 0.7847 |
| Packaging | 10/12 | 10/12 | 0.6580 | 0.6577 |
| CodeCompass | 21/24 | 22/24 | 0.5694 | 0.5729 |
| **All questions** | **55/60 (91.67%)** | **56/60 (93.33%)** | **0.6627** | **0.6641** |

The gain came from one CodeCompass question. One Packaging target moved from rank 16 to 17, outside the prompt in both cases. The other 58 target ranks stayed the same. The change was designed using CodeCompass questions, so this small gain may not carry over to new repositories.

#### The two previously uncited questions

- **Shallow checkout revision.** The target stayed at rank 2. In this run Gemini cited an unknown range. NVIDIA returned a citation to [the checkout code](https://github.com/yashcodesit/CodeCompass/blob/5ca26940e78d47ebbbe0b374270ecf13f26df981/ingest/clone.py#L26-L46) using the same evidence. The original run did not save the rejection reason.
- **Newest snapshot first.** The top semantic result ranked 24th after MiniLM. Moving it to slot 8 brought [the database query](https://github.com/yashcodesit/CodeCompass/blob/5ca26940e78d47ebbbe0b374270ecf13f26df981/index/repo_db.py#L37-L42) into the prompt. Gemini cited it.

### Hello-World timing and automated checks

In the PowerShell example, Gemini `gemini-3.5-flash-lite` returned “The greeting in the README is Hello World!” [Open the cited line ↗](https://github.com/octocat/Hello-World/blob/7fd1a60b01f91b314f59955a4e4d4e80d8edf11d/README#L1-L1)

| Check | Observed result |
| --- | --- |
| Repository | [octocat/Hello-World at `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d`](https://github.com/octocat/Hello-World/tree/7fd1a60b01f91b314f59955a4e4d4e80d8edf11d) |
| Input | 1 eligible file, 1 indexed chunk, 1 question |
| Indexing time | **5.64 seconds** for one call to `index_repo`, including the shallow clone and local storage |
| Response time | **4.48 seconds** for one call to `ask`, including retrieval, Gemini generation and citation checks |
| Citation accuracy | **Not measured**. See the [manual review sheet](docs/citation-review.xlsx). |
| Python tests | **86 passed** in 11.06 seconds |
| Frontend | Production build passed in 3.04 seconds. Automated browser test count was not measured. |

The timing run used a temporary data directory, cached model files and Python's `time.perf_counter()` around each service call. It excluded interpreter startup, browser rendering and initial model downloads. The single result skipped cross-encoder inference. These timings are individual observations. Typical latency, high-percentile latency and large-repository indexing time were **not measured**.

### Retrieval method and data

For each question, the evaluator locates a single expected function using Python's standard library parser. A hit must match the file and include the definition line. Labels are independent of the chunker's own function names. The benchmark uses local Jina vectors and temporary Qdrant collections. It makes no LLM calls.

Each splitter has a 30-line cap for comparison. The app normally uses 100. Line windows can contain several definitions. AST means abstract syntax tree, the structure Tree-sitter uses to separate definitions. Hybrid adds BM25 and rank fusion. The historical tables below compare four strategies through MiniLM reranking. The evaluation commands now also report a fifth strategy that protects the top semantic hit.

| Source revision | Questions | Python files | Line chunks | AST chunks | Indexing time | Answer time | Citation accuracy |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| [CodeCompass `2b8fe80`](https://github.com/yashcodesit/CodeCompass/tree/2b8fe806a5c2f26cecb3beba363d974f13426982) | [24](eval/questions.json) | 21 | 41 | 91 | not measured | not measured | not measured |
| [Requests `411597a`](https://github.com/psf/requests/tree/411597aec6a58dd07c89e27edfd3c092fc5a9cb8/src/requests) | [12](eval/public/requests.json) | 19 | 221 | 426 | not measured | not measured | not measured |
| [Flask `49943b5`](https://github.com/pallets/flask/tree/49943b5a94413a530761350f04e896f76e8d620e/src/flask) | [12](eval/public/flask.json) | 24 | 330 | 578 | not measured | not measured | not measured |
| [Packaging `219904a`](https://github.com/pypa/packaging/tree/219904a1428b96bf7031d11738dc45b42c241b2b/src/packaging) | [12](eval/public/packaging.json) | 22 | 473 | 871 | not measured | not measured | not measured |

### CodeCompass benchmark

<details>
<summary><strong>Original 24-question run and repeat measurements</strong></summary>

The first run searched `cli.py` and the Python modules in `api`, `core`, `index`, `ingest` and `query`. It excluded the frontend, evaluation scripts, questions, tests and documentation.

| Retrieval strategy | Hits in first 8 | Recall@8 | MRR through rank 30 |
| --- | ---: | ---: | ---: |
| Line windows + Jina | 22/24 | **0.9167** | 0.6092 |
| Tree-sitter + Jina | 21/24 | 0.8750 | 0.5414 |
| Tree-sitter + hybrid | 21/24 | 0.8750 | **0.6175** |
| Tree-sitter + hybrid + MiniLM | 21/24 | 0.8750 | 0.5694 |

Line windows found one more target in the first eight results. Hybrid search had the highest MRR. Each question changes Recall@8 by about 4.2 percentage points in this small set.

**Repeat run at [`5ca2694`](https://github.com/yashcodesit/CodeCompass/tree/5ca26940e78d47ebbbe0b374270ecf13f26df981).** On the same date, the same 24 questions and 21 files produced 41 line chunks and 91 AST chunks. All four Recall@8 scores stayed the same. Hybrid MRR changed to **0.5966**. The other three MRR scores matched the table. Hybrid still ranked highest by MRR. The two commits differ in the embedding code, and the runs did not isolate the cause of the change.

</details>

### Public repository benchmark

<details>
<summary><strong>Compare the original four strategies on Requests, Flask and Packaging</strong></summary>

The three public runs searched each package's Python source under `src/` separately. Together they covered **29,822 lines in 65 files**. The pooled scores below give each of the 36 questions equal weight and exclude the CodeCompass run.

| Strategy across all three packages | Hits in first 8 | Recall@8 | MRR through rank 30 |
| --- | ---: | ---: | ---: |
| Line windows + Jina | 31/36 | 0.8611 | 0.4573 |
| Tree-sitter + Jina | 35/36 | **0.9722** | 0.5404 |
| Tree-sitter + hybrid | 34/36 | 0.9444 | **0.7690** |
| Tree-sitter + hybrid + MiniLM | 34/36 | 0.9444 | 0.7250 |

**Did reranking help?** It raised MRR on Flask and Packaging. The loss on Requests was larger than both gains combined. The same 34 targets appeared in the top eight before and after reranking.

| Package | Top-8 hits before to after | Hybrid MRR | Reranked MRR | Improved / unchanged / worsened |
| --- | ---: | ---: | ---: | ---: |
| Requests | 12 to 12 | 0.9167 | 0.7321 | 1 / 7 / 4 |
| Flask | 12 to 12 | 0.7667 | 0.7847 | 3 / 7 / 2 |
| Packaging | 10 to 10 | 0.6236 | 0.6580 | 3 / 7 / 2 |
| **All questions** | **34 to 34** | **0.7690** | **0.7250** | **7 / 21 / 8** |

Flask's `find_best_app` rose from fifth to second. Requests' `raise_for_status` and `dispatch_hook` both fell from first to seventh. See [all 36 rows of ranks](eval/public/ranks.csv). A dash means the target was outside the top 30. For similar work, try `RERANK=false` and compare it with the default. These small sets cover Python code and one target per question. They do not measure answer quality.

</details>

### Repeat the checks

Run these commands from the project root. The self-benchmark uses the current working tree, so edits can change its results. Once the models are cached, `$env:HF_HUB_OFFLINE='1'` lets you run the retrieval tests without model downloads.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m eval.run_eval
```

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

## Manual citation review

**Citation accuracy is not measured.** A retrieval hit means the expected definition was found. A citation check means the exact range was retrieved. Neither tells us whether the answer interpreted the lines correctly.

Download the [Excel workbook](docs/citation-review.xlsx) and save a personal copy. **Full answers** shows the exact app response, model, source count and indexed commit for each question. Columns H–K show the expected function, its ranks before and after protecting the best semantic hit, and why the fallback answered. **Citation review** gives each claim and cited range its own row so you can check them separately.

1. Start at row 10 of **Citation review**. Read the claim in D. The earlier Hello-World example in row 9 is excluded from the score.
2. Select **View lines** in E. Compare the claim with the lines at that commit. In F choose **Yes** if the cited lines support the whole claim, **No** if they do not, or leave it blank while undecided. Use G for notes.
3. Check the reviewed count beside the percentage. Only rows with a claim, a GitHub link and a verdict count. An answer with no citations contributes no pairs. The sheet cannot measure how many claims lack a citation.

## Folder structure

The paths are relative to the repository root. Expand the list for one line per tracked file. Local settings, dependency folders, model caches, generated builds and stored repository data are excluded.

<details>
<summary>Project files and their jobs</summary>

| File | Job |
| --- | --- |
| `.env.example` | Shows the settings and leaves key fields blank. |
| `.gitignore` | Keeps private instructions, secrets, local data and Python caches out of Git. |
| `README.md` | Describes the project, setup, results and limitations. |
| `api/main.py` | Creates the local FastAPI app and registers the repository routes. |
| `api/routes.py` | Queues indexing, lists snapshots, reports progress and returns answers with source links. |
| `api/schemas.py` | Checks input lengths and defines public fields for snapshots and answers. |
| `cli.py` | Runs index and ask commands and prints snapshot details or cited answers. |
| `core/config.py` | Reads local settings, lets environment variables override them and checks limits. |
| `core/models.py` | Defines repository, chunk, search result and answer records. |
| `core/service.py` | Coordinates indexing, retrieval, prompt construction and answer generation. |
| `docs/ARCHITECTURE.md` | Explains the design, files and tradeoffs. |
| `docs/PROGRESS.md` | Records changes, commands, test outcomes and remaining work. |
| `docs/citation-review.xlsx` | Contains 60 live responses, paired target ranks and 89 claim and source pairs with blank verdicts. |
| `eval/public/flask.json` | Labels 12 questions about web requests, configuration, sessions and templates. |
| `eval/public/packaging.json` | Labels 12 questions about Python package metadata, versions and compatibility. |
| `eval/public/ranks.csv` | Records the first matching rank for each target across the four strategies. |
| `eval/public/requests.json` | Labels 12 questions about HTTP requests, redirects, cookies and responses. |
| `eval/questions.json` | Lists natural-language questions and their expected Python files and functions. |
| `eval/run_eval.py` | Builds isolated indexes and prints ranks, Recall@8 and MRR for five strategies. |
| `eval/run_public.py` | Checks the source snapshots and runs paired comparisons per package and overall. |
| `frontend/index.html` | Provides the document where React mounts. |
| `frontend/package-lock.json` | Locks the dependency tree for reproducible npm installs. |
| `frontend/package.json` | Pins frontend dependencies and defines development and build commands. |
| `frontend/public/compass.svg` | Draws the folded map and compass on the welcome screen. |
| `frontend/src/App.jsx` | Manages repository selection, the sidebar, dialogs and status polling. |
| `frontend/src/api.js` | Sends all browser API requests and translates errors into messages. |
| `frontend/src/components/ChatWindow.jsx` | Handles questions, loading states, plain-text replies and model names. |
| `frontend/src/components/IndexStatus.jsx` | Shows indexing stages, processed chunks and a retry option after failure. |
| `frontend/src/components/RepoForm.jsx` | Accepts a public GitHub URL and starts indexing. |
| `frontend/src/components/SourceList.jsx` | Links cited file ranges to the stored GitHub commit. |
| `frontend/src/main.jsx` | Starts React and loads the stylesheet. |
| `frontend/src/styles.css` | Styles the desktop workspace and collapsible mobile menu. |
| `frontend/vite.config.js` | Enables React and proxies development API calls to Uvicorn. |
| `index/embedder.py` | Prepares identifiers and provides Jina or Voyage dense embeddings and FastEmbed BM25. |
| `index/repo_db.py` | Stores and lists snapshot IDs, URLs, commits, status, models and chunk counts. |
| `index/vector_store.py` | Stores, searches and deletes dense and sparse collections and resolves matches to source lines. |
| `ingest/chunker.py` | Splits text into source ranges with names and line numbers. |
| `ingest/clone.py` | Validates the GitHub address, fetches the latest snapshot and records its commit. |
| `ingest/filters.py` | Filters files by path, type and size, then yields readable text. |
| `query/answer.py` | Checks citation ranges and builds GitHub links for either model. |
| `query/llm.py` | Tries each configured model at most once and parses its claims. |
| `query/prompt.py` | Separates system instructions from the question and untrusted source text. |
| `query/providers/chat.py` | Sends one authenticated HTTP request with redirects and retries disabled. |
| `query/providers/gemini.py` | Calls the Gemini OpenAI-compatible endpoint in JSON mode. |
| `query/providers/nvidia.py` | Calls NVIDIA chat completions with Nemotron reasoning disabled. |
| `query/rerank.py` | Loads a local cross-encoder on demand and sorts candidates by relevance. |
| `query/search.py` | Retrieves dense and sparse matches, combines ranks and selects up to eight chunks. |
| `requirements.txt` | Pins direct Python dependencies for ingestion, retrieval, API calls, serving and tests. |
| `tests/conftest.py` | Supplies offline stopwords for tests using the real BM25 encoder. |
| `tests/test_api.py` | Exercises background jobs, input validation, errors and public answer fields. |
| `tests/test_chunker.py` | Checks decorators, line ranges, large functions and fallback splitting. |
| `tests/test_clone.py` | Checks rejected URLs and Git arguments using a simulated Git process. |
| `tests/test_config.py` | Checks settings, key privacy and invalid limits. |
| `tests/test_eval.py` | Checks ranks, labels, source fingerprints and paired comparisons. |
| `tests/test_filters.py` | Checks file exclusions, including a simulated symbolic link. |
| `tests/test_hybrid.py` | Tests keyword indexing, old snapshots, fusion, reranking and the off switch. |
| `tests/test_index.py` | Tests CLI output, multiple batches, persistence, failure cleanup, empty input and mocked Voyage calls. |
| `tests/test_llm.py` | Simulates provider failures and checks call order, timeouts, credentials and no retries. |
| `tests/test_query.py` | Checks search, CLI model names, errors and citation validation offline. |

</details>

## Challenges, limitations and future work

| Current challenge | How the project handles it | Remaining limit or planned change |
| --- | --- | --- |
| Repository contents change | Links use the indexed commit. | The snapshot stays fixed. Index again to see later changes. |
| Very large repositories | The app shallow-clones and skips large individual files. | Filtering happens after cloning. There is no whole-repository size limit. |
| Code in other languages | Readable files can still be searched by line range. | Only Python has syntax-aware splitting. More language grammars are future work. |
| Untrusted content | Cloned code is read as text. The prompt treats repository instructions as data. | A model can still misread code or follow misleading text. Review the cited lines. |
| Sensitive content | Filters skip common environment files. Keys stay in Python. | Filters cannot detect every secret in eligible code. Use only repositories you can share with the configured providers. |
| Local storage and parallel work | The service locks access to local Qdrant inside one process. | Run a single API worker on loopback. Accounts, a durable queue and multi-user storage are planned. |
| Interrupted or failed jobs | The UI shows failed jobs and allows another attempt. | Restarting the backend can leave an unfinished record. Submit the URL again. |
| Model availability | The router reports separate provider errors and can try the fallback. | A listed model may still be unavailable to your account. Check keys, quotas and model access. |
| Chat continuity | Messages stay visible while switching snapshots in one tab. | Reloading clears the transcript. Persistent history and context across turns are planned. |

For a failed clone, check that Git is on PATH and the URL is a public, nonempty repository root. If the browser cannot reach the API, check port 8000 and the Vite proxy. A static frontend build needs its own `/api` proxy.

See the [architecture and interview guide](docs/ARCHITECTURE.md) for design questions and the [progress log](docs/PROGRESS.md) for the history of test runs.

[Back to quick start ↑](#windows-powershell-setup)
