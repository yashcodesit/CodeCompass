<h1 align="center">🧭 CodeCompass</h1>

<p align="center"><strong>Ask about a public GitHub repository. Open the exact lines behind the answer.</strong></p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="docs/ARCHITECTURE.md">Architecture</a> ·
  <a href="docs/BENCHMARKS.md">Benchmarks</a> ·
  <a href="docs/citation-review.xlsx">Review workbook</a> ·
  <a href="LICENSE">MIT license</a>
</p>

CodeCompass helps you find code when you know what a project does but don't know the file or function name. Paste a GitHub URL into the React app or use the Python CLI. Each answer links to the commit you indexed.

**[Watch the 1:27 demo](https://raw.githubusercontent.com/yashcodesit/CodeCompass/main/docs/demo.mp4)** · Follow a GitHub URL through CodeCompass itself. Start with an indexed snapshot, open a citation, then ask “Where is that function called?” without repeating its name.

[![CodeCompass finds two callers of normalize_url and shows the call inside clone_repo on line 27](docs/demo.png)](docs/demo.mp4)

<details>
<summary>See how the next question leads to the exact Git commit</summary>

The follow-up identifies `clone_repo`. Ask how it gets the snapshot’s commit, then open the citation to see [the Git command on lines 45–46](https://github.com/yashcodesit/CodeCompass/blob/5ca26940e78d47ebbbe0b374270ecf13f26df981/ingest/clone.py#L45-L46).

![Gemini’s answer beside the numbered code preview showing git rev-parse HEAD and the saved commit](docs/demo-commit.png)

</details>

## Quick start

Use Git, Python 3.12 and uv. The web app also needs Node.js and npm. Run these commands in Windows PowerShell.

```powershell
git clone https://github.com/yashcodesit/CodeCompass.git
Set-Location CodeCompass
uv venv --python 3.12 .venv
uv pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

Search works without answer keys. For generated answers, edit `.env` and set `GEMINI_API_KEY` or `NVIDIA_API_KEY`. Set both for automatic fallback. Existing settings override the [defaults](.env.example).

| Setting | Default |
| --- | --- |
| Primary | `gemini-3.5-flash-lite` |
| Fallback | `nvidia/nemotron-3.5-super-vl-120b-a12b` |
| Search | Local Jina embeddings + BM25, `RERANK=false` |

> [!IMPORTANT]
> Indexing with Jina runs locally. Live questions can send your question, a short excerpt of the previous turn and selected source code to both providers. Keep keys in the local `.env` file.

### Web app

Start the API in the project root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal at the same root, start the frontend.

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

Open the **Local** URL printed by Vite (usually [localhost:5173](http://127.0.0.1:5173)). Select **Add repository** and index `https://github.com/octocat/Hello-World`. Once it says **Indexed**, ask “What greeting is in the README?” The first run may download model files.

> [!TIP]
> If port 8000 is busy, start Uvicorn with `--port 8011` and change the proxy target in [frontend/vite.config.js](frontend/vite.config.js) to `http://127.0.0.1:8011`. Vite automatically tries another frontend port if 5173 is busy.

### CLI

Stop the API before opening the same snapshot from another process.

```powershell
.\.venv\Scripts\python.exe cli.py index https://github.com/octocat/Hello-World
$repoId = Read-Host "Paste the full repository ID printed above"
.\.venv\Scripts\python.exe cli.py ask $repoId "What greeting is in the README?"
```

## How it works

1. **Index** a shallow clone. Tree-sitter splits Python, JavaScript and TypeScript (including JSX and TSX) by definition. Other readable files use line windows. Existing snapshots stay searchable while a new one indexes.
2. **Search** by meaning and keyword. The app combines ranks and sends up to eight chunks. Set `RERANK=true` to try MiniLM without rebuilding the index.
3. **Check** the answer. Both models cite short IDs such as `C1` using a shared JSON schema. Python checks each ID and builds the file and line links from the index. Open the linked lines to verify each claim.

## Explore the code

- After indexing, pick an example such as “Where is authentication handled?” or type your own question.
- Click a source under a claim to see highlighted lines beside the chat, or in a full-screen preview on phones. **Wrap** toggles long lines. **GitHub** opens the same range at the indexed commit.
- **Copy answer** includes the source links. If a request fails, **Retry** resubmits the original question with its context.
- Check **Search only** or add `--search-only` to `cli.py ask` to skip both answer models. If both fail, the app shows matches automatically.
- Ask “What does login_user do?” then “Where is that function called?” Or click **Find callers** inside a function preview. Caller lookup matches names across files and can miss aliases or mix up unrelated methods.
- Chat shows search and writing progress. **New chat** clears the previous turn.

Existing snapshots still work. Index again only if you want the new JS and TS chunk boundaries on an older snapshot.

## Results

In the December 28 live benchmark, **59 of 60 questions received cited answers on the first pass**, up from 56. Neither provider returned an unknown citation or malformed response. One question about snapshot sorting still returned only search matches after a second submission. The previous run reached 60 cited answers after four resubmissions.

Median first-pass time fell from **8.11 to 5.44 seconds**. Retrieval stayed at **55/60** expected definitions in the top eight and **0.7000 MRR**. Human citation accuracy is **not measured**. The [review workbook](docs/citation-review.xlsx) has 95 claim and source pairs with blank verdicts.

[Results and reproduction steps](docs/BENCHMARKS.md) · [Settings and design](docs/ARCHITECTURE.md) · [Test history](docs/PROGRESS.md)

## Development

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend run build
```

CodeCompass is a local, single-user app. Keep it on loopback. See the [MIT license](LICENSE) for reuse terms.
