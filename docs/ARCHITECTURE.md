# CodeCompass architecture

## Phase 1 data flow

The ingestion functions can be called directly. A shared service will connect them in Phase 2.

1. Load settings. The default limits are 500,000 bytes per file and 100 lines per chunk.
2. Pass an HTTPS GitHub repository URL and a new folder path to the clone helper. Git downloads a shallow snapshot. The returned record identifies the exact commit.
3. Walk that folder and read eligible files as data. Never import or run the downloaded code.
4. Pass each path and its text to the chunker. Python module code, decorated functions, class summaries and methods get separate ranges. A class summary contains its header and other code outside methods. Nested functions stay with their enclosing function. Other text and unparseable Python use line windows.

## Files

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
| `README.md` | Existing project overview. |

## Design and interview questions

**Why use Python and dataclasses?** Python has bindings for the parser and planned search tools. Frozen dataclasses make the data passed between steps explicit.

**Why use Git instead of downloading a ZIP?** Git supplies the commit hash. Future links can point to exactly the lines read, even after the default branch changes. A shallow clone reduces history downloads.

**Why use Tree-sitter?** Its syntax tree identifies definitions and decorators without executing Python. Fixed line windows can separate a decorator from its function. Very large definitions still need windows, so each part keeps its name.

**How are line numbers checked?** Tree-sitter counts rows from zero. Chunks count from one and include both endpoints. Tests compare the stored text to the corresponding source lines.

**Why python-dotenv and pytest?** The settings loader reads a local file without changing the process environment. pytest supplies temporary folders and repeatable offline checks.

**What are the limits?** File size checks happen after cloning. Large repositories can still use substantial disk space. Filename filters cannot detect every embedded secret. Minification detection uses filenames and long JavaScript or CSS lines as clues.
