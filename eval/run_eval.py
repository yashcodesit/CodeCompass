"""Benchmark CodeCompass retrieval locally and print per-question ranks and summary metrics."""

import ast
import json
from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

from core.config import JINA, load_settings
from core.models import Chunk, SearchResult
from index.embedder import Embedder
from index.vector_store import VectorStore
from ingest.chunker import chunk_file
from ingest.filters import iter_files
from query.rerank import rerank
from query.search import fuse, protect_semantic

ROOT = Path(__file__).resolve().parents[1]
WINDOW = 30
STRATEGIES = ("Lines", "AST", "AST + hybrid", "AST + hybrid + rerank", "Protected semantic")


@dataclass(frozen=True)
class Question:
    question: str
    file: str
    function: str
    line: int


def corpus() -> dict[str, str]:
    files = {"cli.py": (ROOT / "cli.py").read_text(encoding="utf-8")}
    for folder in ("api", "core", "index", "ingest", "query"):
        for path, text in iter_files(ROOT / folder, 500_000):
            if path.endswith(".py"):
                files[f"{folder}/{path}"] = text
    return files


def questions(files: dict[str, str], path: Path = ROOT / "eval/questions.json") -> list[Question]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not rows:
        raise ValueError("No evaluation questions")
    result = []
    for row in rows:
        file, name = row["file"], row["function"]
        # Resolve labels independently of Tree-sitter, including for plain line windows.
        lines = [
            node.lineno for node in ast.walk(ast.parse(files.get(file, "")))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
        ]
        if len(lines) != 1:
            raise ValueError(f"Expected one definition of {file}:{name}, found {len(lines)}")
        result.append(Question(row["question"], file, name, lines[0]))
    return result


def line_chunks(path: str, text: str) -> list[Chunk]:
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    chunks = []
    for start in range(0, len(lines), WINDOW):
        block = lines[start:start + WINDOW]
        content = "\n".join(block)
        if content.strip():
            chunks.append(Chunk(path, start + 1, start + len(block), content, "text"))
    return chunks


def first_rank(target: Question, hits: list[SearchResult]) -> int | None:
    for rank, hit in enumerate(hits, 1):
        chunk = hit.chunk
        if chunk.path == target.file and chunk.start_line <= target.line <= chunk.end_line:
            return rank
    return None


def metrics(ranks: list[int | None]) -> tuple[float, float]:
    if not ranks:
        raise ValueError("No ranks to score")
    recall = sum(rank is not None and rank <= 8 for rank in ranks) / len(ranks)
    mrr = sum(1 / rank for rank in ranks if rank is not None) / len(ranks)
    return recall, mrr


def evaluate(files: dict[str, str], cases: list[Question], encoder: Embedder,
             *, batch_by_size: bool = False) -> dict[str, list[int | None]]:
    ranks: dict[str, list[int | None]] = {name: [] for name in STRATEGIES}
    vectors = [encoder.question(case.question) for case in cases]
    for mode in ("Lines", "AST"):
        chunks = []
        for path, text in files.items():
            if mode == "Lines":
                chunks.extend(line_chunks(path, text))
            else:
                chunks.extend(chunk_file(path, text, WINDOW))
        print(f"{mode}: {len(chunks)} chunks", flush=True)
        if batch_by_size:
            # Reduce padding on larger corpora by embedding similarly sized chunks together.
            chunks.sort(key=lambda chunk: len(chunk.text))
        with TemporaryDirectory() as tmp, closing(VectorStore(Path(tmp), mode)) as store:
            for offset in range(0, len(chunks), 8):
                batch = chunks[offset:offset + 8]
                store.save(batch, encoder.documents(batch), offset)
                if batch_by_size and (offset % 80 == 72 or offset + 8 >= len(chunks)):
                    print(f"  Embedded {offset + len(batch)}/{len(chunks)}", flush=True)
            for case, vector in zip(cases, vectors, strict=True):
                dense = store.search(vector, limit=30)
                ranks[mode].append(first_rank(case, dense))
                if mode == "AST":
                    hybrid = fuse(dense, store.keyword_search(case.question, limit=30))
                    ranked = rerank(case.question, hybrid, limit=30)
                    ranks["AST + hybrid"].append(first_rank(case, hybrid))
                    ranks["AST + hybrid + rerank"].append(first_rank(case, ranked))
                    ranks["Protected semantic"].append(first_rank(case, protect_semantic(ranked, dense)))
    return ranks


def main() -> None:
    files = corpus()
    cases = questions(files)
    print(f"{len(cases)} questions, {len(files)} Python files, {WINDOW} lines maximum", flush=True)
    settings = replace(load_settings(), embedding_model=JINA)
    ranks = evaluate(files, cases, Embedder(settings))
    print("First matching rank in strategy order (- means outside the top 30)")
    for i, case in enumerate(cases):
        scores = " ".join(f"{values[i] or '-':>3}" for values in ranks.values())
        print(f"{scores}  {case.file}:{case.function}")
    print(f"{'Strategy':<24} {'Hits@8':>8} {'Recall@8':>10} {'MRR':>8}")
    for name, values in ranks.items():
        recall, mrr = metrics(values)
        hits = sum(rank is not None and rank <= 8 for rank in values)
        print(f"{name:<24} {hits:>5}/{len(cases)} {recall:>10.4f} {mrr:>8.4f}")


if __name__ == "__main__":
    main()
