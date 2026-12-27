"""Split source text for indexing and return chunks with inclusive, one-based lines."""

from tree_sitter import Language, Node, Parser
import tree_sitter_python

from core.models import Chunk

PYTHON = Language(tree_sitter_python.language())


def chunk_file(path: str, text: str, max_lines: int) -> list[Chunk]:
    if max_lines < 1:
        raise ValueError("max_lines must be positive")
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    chunks: list[Chunk] = []

    def emit(start: int, stop: int, kind: str, owner: str | None = None,
             name: str | None = None) -> None:
        for first in range(start, stop, max_lines):
            end = min(first + max_lines, stop)
            content = "\n".join(lines[first:end])
            if content.strip():
                chunks.append(Chunk(path, first + 1, end, content, kind, owner, name))

    def split_scope(scope: Node, start: int, stop: int, owner: str | None = None) -> None:
        kind = "class" if owner else "module"
        for child in scope.named_children:
            node = child.child_by_field_name("definition") or child
            if node.type not in {"function_definition", "class_definition"}:
                continue
            first = child.start_point.row
            end = child.end_point.row + 1
            emit(start, first, kind, owner)
            name = node.child_by_field_name("name").text.decode("utf-8")
            if node.type == "class_definition":
                qualified = f"{owner}.{name}" if owner else name
                split_scope(node.child_by_field_name("body"), first, end, qualified)
            else:
                emit(first, end, "method" if owner else "function", owner, name)
            start = end
        emit(start, stop, kind, owner)

    if path.lower().endswith((".py", ".pyi")):
        root = Parser(PYTHON).parse(text.encode("utf-8")).root_node
        if not root.has_error:
            split_scope(root, 0, len(lines))
            return chunks
    # Invalid Python is still useful for text search.
    emit(0, len(lines), "text")
    return chunks
