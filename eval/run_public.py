"""Run the four retrieval strategies on pinned public source trees and print paired ranks."""

import argparse
import hashlib
import json
from dataclasses import replace
from pathlib import Path

from core.config import JINA, load_settings
from eval.run_eval import ROOT, STRATEGIES, evaluate, metrics, questions
from index.embedder import Embedder
from ingest.filters import iter_files

# Check the exact Python inputs independently of Git configuration and line endings.
PACKAGES = {
    "psf/requests": "6b7db1c316e37865c594f07018751edfffdc921f8e31da2cec0086223ec7ad59",
    "pallets/flask": "e411cfcc71df5502c02a0330c0e1e9ae94bcd9551c77b18db3c370476fa25c6a",
    "pypa/packaging": "a2c3d5ee7bed12365724ef480f2374d1fbe11d1a72ebacc13d4b876f98e5a9e7",
}


def sources(root: Path, package: str, digest: str) -> dict[str, str]:
    files = {
        f"src/{package}/{path}": text.replace("\r\n", "\n")
        for path, text in iter_files(root / "src" / package, 500_000)
        if path.endswith(".py")
    }
    signature = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    if signature != digest:
        raise ValueError(f"Missing or changed sources at {root}. Check the README revisions.")
    return files


def summarize(ranks: dict[str, list[int | None]]) -> None:
    for name, values in ranks.items():
        recall, mrr = metrics(values)
        print(f"{name:<24} Recall@8 {recall:.4f}  MRR {mrr:.4f}")
    for left, right in zip(STRATEGIES[2:], STRATEGIES[3:]):
        before, after = ranks[left], ranks[right]
        changes = [(a or 31) - (b or 31) for a, b in zip(before, after, strict=True)]
        print(f"{left} -> {right}")
        print("Better / same / worse:", sum(d > 0 for d in changes), changes.count(0),
              sum(d < 0 for d in changes), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", choices=PACKAGES, help="Run just one repository")
    parser.add_argument("--threads", type=int, default=6, help="Local embedding CPU threads")
    args = parser.parse_args()
    datasets = {}
    for slug, digest in PACKAGES.items():
        if args.repo and slug != args.repo:
            continue
        package = slug.split("/")[1]
        files = sources(ROOT / ".data/benchmarks" / slug, package, digest)
        cases = questions(files, ROOT / "eval/public" / f"{package}.json")
        datasets[slug] = files, cases
        print(slug, len(files), "files,", len(cases), "targets verified", flush=True)

    encoder = Embedder(replace(load_settings(), embedding_model=JINA), threads=args.threads)
    totals: dict[str, list[int | None]] = {name: [] for name in STRATEGIES}
    for slug, (files, cases) in datasets.items():
        print(slug, sum(len(text.splitlines()) for text in files.values()), "lines", flush=True)
        ranks = evaluate(files, cases, encoder, batch_by_size=True)
        for i, case in enumerate(cases):
            print(case.file, case.function, *(ranks[name][i] or "-" for name in STRATEGIES))
        summarize(ranks)
        for name in STRATEGIES:
            totals[name].extend(ranks[name])
    if len(datasets) > 1:
        print("Pooled results")
        summarize(totals)


if __name__ == "__main__":
    main()
