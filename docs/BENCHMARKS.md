# CodeCompass benchmarks

[Quick start](../README.md) · [Live answers](#live-benchmark-results) · [Reproduce retrieval](#repeat-the-checks) · [Review workbook](citation-review.xlsx)

## Live benchmark results

On December 28, 2026, the app returned **59 cited answers on the first pass**, three more than in the [previous hybrid run](#earlier-hybrid-run-with-file-and-line-citations). All four questions that previously needed a second submission succeeded on the first pass. One other question still returned only search matches after resubmission.

| Measure | Previous hybrid run | Hybrid with citation IDs and JSON schema |
| --- | ---: | ---: |
| Cited answers on first submission | 56/60 | 59/60 |
| First-pass fallback answers / attempts | 7/11 | 8/9 |
| First-pass unknown citations across providers | 5 | 0 |
| First-pass response format errors | 2 | 0 |
| First-pass Gemini HTTP 503 errors | 6 | 8 |
| Questions submitted a second time | 4 | 1 |
| Final answers with citations | 60/60 | 59/60 |
| Final Gemini / NVIDIA answers | 52 / 8 | 51 / 8 |
| Claim and source pairs | 87 | 95 |
| Mean first-pass time | 9.11 s | 6.25 s |
| Median first-pass time | 8.11 s | 5.44 s |
| Recall@8 | 55/60 (91.67%) | 55/60 (91.67%) |
| MRR through rank 30 | 0.7000 | 0.7000 |

| Repository | First-pass cited answers before | First-pass cited answers now | Gemini now | NVIDIA now | New pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| CodeCompass | 23/24 | 23/24 | 18 | 5 | 31 |
| Requests | 11/12 | 12/12 | 11 | 1 | 15 |
| Flask | 11/12 | 12/12 | 12 | 0 | 24 |
| Packaging | 11/12 | 12/12 | 10 | 2 | 25 |

**Why one question stayed unanswered.** CodeCompass 15 asks where snapshot history is sorted newest first. The [database method](https://github.com/yashcodesit/CodeCompass/blob/5ca26940e78d47ebbbe0b374270ecf13f26df981/index/repo_db.py) ranked 11th in both runs, outside the eight chunks sent to the models. Both models reported no evidence. On a separate submission Gemini returned HTTP 503 and NVIDIA again found no evidence. The workbook records the search-only response and excludes its eight matches from citation scoring.

**Method.** This run used the changes to the answer pipeline in this revision, based on [7447262](https://github.com/yashcodesit/CodeCompass/commit/74472622ae3560f39b63b12fb47aea7ac72a4693). The same 60 independent FastAPI requests used the same [four indexed commits](#december-27-live-benchmark-with-reranking), 30-line chunks, Jina and BM25 with reranking off. All 60 target ranks matched the earlier run. Indexes were reused. Both runs used Gemini `gemini-3.5-flash-lite` and NVIDIA `nvidia/nemotron-3.5-super-vl-120b-a12b` on the same Windows machine (Core i5-13500H, 15.7 GiB). Times include retrieval and automatic fallback, excluding separate resubmissions. Live provider latency and availability vary, so this comparison cannot isolate the effect of each change.

The [review workbook](citation-review.xlsx) includes all 60 responses and their earlier counterparts. A valid citation ID confirms that the source was available. Human citation accuracy is **not measured**.

## Earlier hybrid run with file and line citations

On December 28, 2026, [CodeCompass a9aa069](https://github.com/yashcodesit/CodeCompass/commit/a9aa06929f147db359dbbc19b265a95acb972507) processed 60 independent questions through FastAPI’s `/ask` route. The app used the [same four saved Python indexes](#december-27-live-benchmark-with-reranking), 30-line chunks, local Jina embeddings and BM25. The current default skips MiniLM reranking. The previous run used MiniLM and protected the best semantic result.

| Measure | December 27 | December 28 |
| --- | ---: | ---: |
| Expected definition in top eight | 56/60 (93.33%) | 55/60 (91.67%) |
| Mean reciprocal rank through 30 | 0.6641 | 0.7000 |
| Cited answers on first submission | 59/60 | 56/60 |
| Questions submitted a second time | 1 | 4 |
| Final answers with citations | 60/60 | 60/60 |
| Final Gemini / NVIDIA answers | 55 / 5 | 52 / 8 |
| Claim and source pairs | 89 | 87 |
| First submission time, mean / median | Not measured | 9.11 s / 8.11 s |

The first pass yielded 49 Gemini answers, seven NVIDIA answers and four search-only replies. CodeCompass 11 failed citation validation on Gemini and response parsing on NVIDIA. Gemini returned HTTP 503 on Requests 9, Flask 4 and Packaging 2. NVIDIA returned an invalid response on Requests 9 and unknown citations on the other two. Each model had at most one attempt per submission.

Each of the four search-only questions received one separate resubmission. Gemini answered three and NVIDIA answered Flask 4. Across all 60 final answers, 41 cited the same set of source ranges as before. One range can support several claims, so the workbook lists 87 pairs across 81 cited ranges counted per answer.

| Repository | Final cited answers | Gemini | NVIDIA | Pairs |
| --- | ---: | ---: | ---: | ---: |
| CodeCompass | 24/24 | 20 | 4 | 30 |
| Requests | 12/12 | 12 | 0 | 15 |
| Flask | 12/12 | 9 | 3 | 25 |
| Packaging | 12/12 | 11 | 1 | 17 |

Timing covers each in-process API request from retrieval through the response, including any automatic fallback. It excludes separate resubmissions and browser time. The Windows machine reported an Intel Core i5-13500H and 15.7 GiB of memory. The run reused the indexes, so indexing time was not measured.

**Retrieval changed most on Requests.** Its MRR rose from 0.7321 to 0.9167. CodeCompass also rose (0.5729 to 0.5966), while Flask fell (0.7847 to 0.7667) and Packaging fell (0.6577 to 0.6236). The one lost top-eight hit was CodeCompass 15, about sorting snapshot history. Its target moved from rank 8 to 11. The other misses were CodeCompass 7 and 11 and Packaging 8 and 12.

The [earlier workbook](https://github.com/yashcodesit/CodeCompass/blob/74472622ae3560f39b63b12fb47aea7ac72a4693/docs/citation-review.xlsx) compares this run with December 27. Human citation accuracy is **not measured**. Model availability and output can vary between submissions, so changes in answer coverage cannot be attributed to reranking alone. This benchmark covers standalone Python questions. It does not evaluate follow-ups, caller lookup or JavaScript and TypeScript splitting.

## Previous answer review (December 27)

I compared the original model responses with the source ranges at the indexed commits. This is an **AI review** of the reranking-enabled run. The workbook's human verdicts remain blank. Human citation accuracy is **not measured**.

| Repository | Full answers | Partial | Incorrect | Fully supported pairs |
| --- | ---: | ---: | ---: | ---: |
| Requests | 11 | 1 | 0 | 11/15 |
| Flask | 9 | 3 | 0 | 18/23 |
| Packaging | 8 | 3 | 1 | 8/21 |
| CodeCompass | 19 | 4 | 1 | 19/30 |
| **Total** | **47/60 (78.3%)** | **11** | **2** | **56/89 (62.9%)** |

**Answer quality.** I read the question, response and citations together. A full answer addressed the question with evidence and no material error. Partial answers had useful information but omitted a key step, mixed in an unrelated detail or lacked enough evidence. Incorrect answers got the central point wrong. The two incorrect answers named a prerelease helper instead of [the general constraint check](https://github.com/pypa/packaging/blob/219904a1428b96bf7031d11738dc45b42c241b2b/src/packaging/specifiers.py#L1173-L1206) and confused [point IDs](https://github.com/yashcodesit/CodeCompass/blob/5ca26940e78d47ebbbe0b374270ecf13f26df981/index/vector_store.py#L73-L86) with a client ID.

**Citation support.** Each of the 89 pairs earned Yes only if its single range supported the entire claim. For instance, the upload answer cites the method definition, an import and the encoder call separately. The three ranges together explain the answer, but each alone is incomplete. Long answers contribute more pairs. The earlier Hello-World demonstration is excluded.

The [archived workbook](https://github.com/yashcodesit/CodeCompass/blob/a9aa06929f147db359dbbc19b265a95acb972507/docs/citation-review.xlsx) retains those AI judgments. They apply only to the December 27 answers.

## Choosing the default

With `RERANK=false`, the app returns hybrid search results in fusion order. I compared the saved positions of the expected definition across the same 60 questions and verified the top eight through the updated search code on all four existing indexes. The comparison uses the original 30-line benchmark chunks. No new answers were generated.

| Search mode | Public packages, hits | Public MRR@30 | All 60, hits | All MRR@30 |
| --- | ---: | ---: | ---: | ---: |
| **Hybrid only (default)** | 34/36 | **0.7690** | 55/60 | **0.7000** |
| Hybrid + MiniLM alone | 34/36 | 0.7250 | 55/60 | 0.6627 |
| Hybrid + MiniLM + protected semantic hit (`RERANK=true`) | 34/36 | 0.7248 | **56/60** | 0.6641 |

Hybrid alone put the target nearer the top on average. Enabling reranking recovered one extra CodeCompass definition in the first eight. The three public packages had the same top-eight hit count either way. Answer quality with the new default has not been measured. Changing the switch requires no re-indexing.

## Historical benchmark runs

### Run conditions

The runs below took place on **December 27, 2026**, local time. The test machine reported Windows 11, an Intel Core i5-13500H with 12 cores and 16 logical processors, and 15.7 GiB of physical memory. These hardware details were read during the timing run on the same machine. The earlier retrieval runs did not record separate hardware logs. The public evaluation used six Jina CPU threads. The single-project evaluation used two.

The original CodeCompass self-benchmark used [`2b8fe80`](https://github.com/yashcodesit/CodeCompass/commit/2b8fe806a5c2f26cecb3beba363d974f13426982). The public retrieval benchmark and Hello-World timing run used [`5ca2694`](https://github.com/yashcodesit/CodeCompass/commit/5ca26940e78d47ebbbe0b374270ecf13f26df981). The December 27 live benchmark, Python tests and frontend build used [`132a585`](https://github.com/yashcodesit/CodeCompass/commit/132a585c9649c64978b9b5b4e5c2e1269d2c01a7).

### December 27 live benchmark with reranking

**All 60 final responses included citations.** The first pass produced 59 cited answers. On CodeCompass question 11, Gemini cited an unknown range and NVIDIA returned an invalid response format. A separate submission succeeded with Gemini. Each model was tried at most once per submission. The [previous run](https://github.com/yashcodesit/CodeCompass/tree/0f094183f53ebdf954c36834a36988eb3581ba19) had 58 cited responses after one resubmission.

**Human citation accuracy is not measured.** The [archived workbook](https://github.com/yashcodesit/CodeCompass/blob/a9aa06929f147db359dbbc19b265a95acb972507/docs/citation-review.xlsx) contains all final responses and 89 claim and source pairs with blank human verdicts. Four questions received citations even though the expected function was outside the first eight results. Review the lines to judge whether they support each claim.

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

In the original PowerShell example, Gemini `gemini-3.5-flash-lite` returned “The greeting in the README is Hello World!” [Open the cited line ↗](https://github.com/octocat/Hello-World/blob/7fd1a60b01f91b314f59955a4e4d4e80d8edf11d/README#L1-L1)

| Check | Observed result |
| --- | --- |
| Repository | [octocat/Hello-World at `7fd1a60b01f91b314f59955a4e4d4e80d8edf11d`](https://github.com/octocat/Hello-World/tree/7fd1a60b01f91b314f59955a4e4d4e80d8edf11d) |
| Input | 1 eligible file, 1 indexed chunk, 1 question |
| Indexing time | **5.64 seconds** for one call to `index_repo`, including the shallow clone and local storage |
| Response time | **4.48 seconds** for one call to `ask`, including retrieval, Gemini generation and citation checks |
| Citation accuracy | **Not measured**. See the [manual review sheet](citation-review.xlsx). |
| Python tests | **86 passed** in 11.06 seconds |
| Frontend | Production build passed in 3.04 seconds. Automated browser test count was not measured. |

The timing run used a temporary data directory, cached model files and Python's `time.perf_counter()` around each service call. It excluded interpreter startup, browser rendering and initial model downloads. The single result skipped cross-encoder inference. These timings are individual observations. Typical latency, high-percentile latency and large-repository indexing time were **not measured**.

### Retrieval method and data

For each question, the evaluator locates a single expected function using Python's standard library parser. A hit must match the file and include the definition line. Labels are independent of the chunker's own function names. The benchmark uses local Jina vectors and temporary Qdrant collections. It makes no LLM calls.

Each splitter has a 30-line cap for comparison. The app normally uses 100. Line windows can contain several definitions. AST means abstract syntax tree, the structure Tree-sitter uses to separate definitions. Hybrid adds BM25 and rank fusion. The historical tables below compare four strategies through MiniLM reranking. The evaluation commands now also report a fifth strategy that protects the top semantic hit.

| Source revision | Questions | Python files | Line chunks | AST chunks | Indexing time | Answer time | Citation accuracy |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| [CodeCompass `2b8fe80`](https://github.com/yashcodesit/CodeCompass/tree/2b8fe806a5c2f26cecb3beba363d974f13426982) | [24](../eval/questions.json) | 21 | 41 | 91 | not measured | not measured | not measured |
| [Requests `411597a`](https://github.com/psf/requests/tree/411597aec6a58dd07c89e27edfd3c092fc5a9cb8/src/requests) | [12](../eval/public/requests.json) | 19 | 221 | 426 | not measured | not measured | not measured |
| [Flask `49943b5`](https://github.com/pallets/flask/tree/49943b5a94413a530761350f04e896f76e8d620e/src/flask) | [12](../eval/public/flask.json) | 24 | 330 | 578 | not measured | not measured | not measured |
| [Packaging `219904a`](https://github.com/pypa/packaging/tree/219904a1428b96bf7031d11738dc45b42c241b2b/src/packaging) | [12](../eval/public/packaging.json) | 22 | 473 | 871 | not measured | not measured | not measured |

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

Flask's `find_best_app` rose from fifth to second. Requests' `raise_for_status` and `dispatch_hook` both fell from first to seventh. See [all 36 rows of ranks](../eval/public/ranks.csv). A dash means the target was outside the top 30. Hybrid alone is now the default. These small sets cover Python code and one target per question. They do not measure answer quality.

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

**Human citation accuracy is not measured.** A retrieval hit means the expected definition was found. A citation check means the exact range was retrieved. Neither tells us whether the answer interpreted the lines correctly.

Download the [Excel workbook](citation-review.xlsx) and save a personal copy. **Full answers** shows the exact app response, model, source count and indexed commit for each question. Columns H–K show the expected function, the previous and current ranks, and any Gemini issue on the final submission. L gives the first submission time in seconds. M–N retain the previous model and answer. O–P show the original reply and second submission time when needed. Q gives the previous first-pass time and R lists provider issues on the new first pass. **Citation review** gives each claim and cited range its own row so you can check them separately.

1. Start at row 10 of **Citation review**. Read the claim in D. The earlier Hello-World example in row 9 is excluded from the score.
2. Select **View lines** in E. Compare the claim with the lines at that commit. In F choose **Yes** if the cited lines support the whole claim, **No** if they do not, or leave it blank while undecided. Use G for notes.
3. Check the reviewed count beside the percentage. Only rows with a claim, a GitHub link and a verdict count. An answer with no citations contributes no pairs. The sheet cannot measure how many claims lack a citation.
