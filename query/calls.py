"""Resolve short follow-ups and find incoming call edges in stored source files."""

import re
from collections.abc import Iterator
from itertools import groupby

from core.config import Settings
from core.models import Answer, Chunk, Repo
from ingest.chunker import parse_source
from query.answer import with_sources
from query.search import open_snapshot

REFERENCE = re.compile(r"\b(it|its|that|this|those|these|they|them|there|he|she)\b", re.I)
NAME = r"[\w$]+(?:\.[\w$]+)*"


def contextualize(question: str, previous: str, symbol: str) -> str:
    if re.search(r"\bthis (repository|repo|project|codebase)\b", question, re.I):
        return question
    if previous and (REFERENCE.search(question) or re.match(r"^(and|what about|why)\b", question, re.I)):
        return f"{question}\nPrevious topic: {symbol} {previous}"
    return question


def call_target(question: str, symbol: str) -> str | None:
    match = re.fullmatch(
        rf"(?:(?:what|who|which functions?|which methods?) calls? (.+?)|"
        rf"where (?:is|was) (.+?) (?:being )?called(?: from)?)[?.!]*", question, re.I
    )
    if not match:
        return None
    name = (match[1] or match[2]).strip().strip("`").removesuffix("()").strip("`")
    if name.lower() in {"it", "this", "that", "that function", "this function", "that method"}:
        if not symbol:
            return ""
        name = symbol
    return name.split(".")[-1] if re.fullmatch(NAME, name) else None


def incoming(chunks: list[Chunk], target: str) -> Iterator[tuple[int, Chunk]]:
    """Reassemble one file including gaps left by skipped blank lines."""
    if not any(target in chunk.text for chunk in chunks):
        return
    lines = []
    for chunk in chunks:
        lines.extend([""] * (chunk.start_line - 1 - len(lines)))
        lines.extend(chunk.text.split("\n"))
    root = parse_source(chunks[0].path, "\n".join(lines))
    if root is None or root.has_error:
        return
    stack = [(root, "<module>")]
    while stack:
        node, caller = stack.pop()
        if node.type in {"function_definition", "function_declaration", "method_definition",
                         "generator_function_declaration", "function_expression",
                         "arrow_function", "generator_function"}:
            name = node.child_by_field_name("name") or node.parent.child_by_field_name("name")
            caller = name.text.decode() if name else "<anonymous>"
        if node.type in {"call", "call_expression"}:
            fn = node.child_by_field_name("function")
            if fn and fn.type in {"attribute", "member_expression"}:
                fn = fn.child_by_field_name("attribute") or fn.child_by_field_name("property")
            if fn and fn.type in {"identifier", "property_identifier"} and fn.text.decode() == target:
                row = fn.start_point.row
                first, end = max(0, row - 2), min(len(lines), row + 3)
                yield row + 1, Chunk(chunks[0].path, first + 1, end,
                                     "\n".join(lines[first:end]), "call", function_name=caller)
        stack.extend((child, caller) for child in reversed(node.named_children))


def callers(settings: Settings, repo: Repo, target: str) -> Answer:
    sources = {}
    edges = []
    with open_snapshot(settings, repo) as store:
        for _, group in groupby(store.iter_chunks(), key=lambda c: c.path):
            for line, chunk in incoming(list(group), target):
                edge = f"{chunk.function_name} → {target}  ({chunk.path}:{line})"
                if edge in edges:
                    continue
                if len(edges) == 8:
                    edges.append("More calls exist. Showing the first eight.")
                    break
                edges.append(edge)
                sources[chunk.path, chunk.start_line, chunk.end_line] = chunk
            if len(edges) > 8:
                break
    if not edges:
        return Answer(f"No direct calls to {target} found in parseable Python, JS or TS files.", (), ())
    text = "Possible callers matched by name across files\n" + "\n".join(edges)
    return with_sources(repo, text, list(sources.values()))
