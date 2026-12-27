# CodeCompass architecture

## Indexing data flow

The CLI passes the URL to `core.service.index_repo`. Only the service coordinates the following steps.

1. Load settings. The default limits are 500,000 bytes per file and 100 lines per chunk.
2. Pass an HTTPS GitHub repository URL and a new folder path to the clone helper. Git downloads a shallow snapshot. The returned record identifies the exact commit.
3. Walk that folder and read eligible files as data. Never import or run the downloaded code.
4. Pass each path and its text to the chunker. Python module code, decorated functions, class summaries and methods get separate ranges. A class summary contains its header and other code outside methods. Nested functions stay with their enclosing function. Other text and unparseable Python use line windows.

5. Save an indexing record in SQLite after cloning. Prefix each chunk with its path and any class and function names. Encode batches with FastEmbed running Jina locally. Selecting Voyage explicitly sends this content to its API.
6. Store each vector with the original chunk in a Qdrant collection named for the repository ID. Save the final chunk count and ready status in SQLite. On a batch error, remove the partial collection and mark the record failed. The temporary clone is removed when the operation ends.

## Files

| File | What it does |
| --- | --- |
| `cli.py` | Runs the index command and prints the repository ID, commit, chunk count and status. |
| `core/service.py` | Connects cloning, filtering, chunking, embedding and storage in batches of eight. |
| `index/embedder.py` | Adds file and symbol names to code and generates local Jina or optional Voyage vectors. |
| `index/vector_store.py` | Writes, searches and deletes local Qdrant collections with source text and line numbers. |
| `index/repo_db.py` | Saves and reads repository metadata and indexing status in SQLite. |
| `tests/test_index.py` | Tests CLI output, multiple batches, persistence, failure cleanup, empty input and mocked Voyage calls. |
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
| `README.md` | Existing project overview. |

## Design and interview questions

**Why SQLite and Qdrant?** SQLite looks up exact repository IDs and records the model and revision. Qdrant ranks vectors by cosine similarity and returns their source metadata. Both run locally under `DATA_DIR`. Local Qdrant locks its directory, so run one index command at a time.

**Why save the embedding model?** Queries need the same vector space as the documents. The default Jina model runs locally via FastEmbed and produces 768 dimensions. Voyage is an optional hosted alternative. Each indexing run creates a separate snapshot, even for the same URL.

**How much data stays on disk?** The temporary checkout goes away. The index retains eligible source text and vectors in the data directory. Choose a directory outside cloud-synced folders if you want to avoid synchronization. The model cache is separate.

**Why use Python and dataclasses?** Python has bindings for the parser and planned search tools. Frozen dataclasses make the data passed between steps explicit.

**Why use Git instead of downloading a ZIP?** Git supplies the commit hash. Future links can point to exactly the lines read, even after the default branch changes. A shallow clone reduces history downloads.

**Why use Tree-sitter?** Its syntax tree identifies definitions and decorators without executing Python. Fixed line windows can separate a decorator from its function. Very large definitions still need windows, so each part keeps its name.

**How are line numbers checked?** Tree-sitter counts rows from zero. Chunks count from one and include both endpoints. Tests compare the stored text to the corresponding source lines.

**Why python-dotenv and pytest?** The settings loader reads a local file without changing the process environment. pytest supplies temporary folders and repeatable offline checks.

**What are the limits?** File size checks happen after cloning. Large repositories can still use substantial disk space. Filename filters cannot detect every embedded secret. Minification detection uses filenames and long JavaScript or CSS lines as clues.
