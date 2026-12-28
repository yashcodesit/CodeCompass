"""Split source text for indexing and return chunks with inclusive, one-based lines."""

from tree_sitter import Language, Node, Parser
import tree_sitter_python
import tree_sitter_javascript
import tree_sitter_typescript

from core.models import Chunk

PYTHON = Language(tree_sitter_python.language())


JAVASCRIPT = Language(tree_sitter_javascript.language())
TYPESCRIPT = Language(tree_sitter_typescript.language_typescript())
TSX = Language(tree_sitter_typescript.language_tsx())


def parse_source(path: str, text: str) -> Node | None:
    path = path.lower()
    for extensions, grammar in (
        ((".py", ".pyi"), PYTHON),
        ((".js", ".jsx", ".mjs", ".cjs"), JAVASCRIPT),
        ((".ts", ".mts", ".cts"), TYPESCRIPT),
        ((".tsx",), TSX),
    ):
        if path.endswith(extensions):
            return Parser(grammar).parse(text.encode("utf-8")).root_node
    return None


def definition(child: Node) -> Node | None:
    node = child.child_by_field_name("definition") or child
    if node.type == "export_statement":
        node = node.child_by_field_name("declaration") or node
    if node.type in {"lexical_declaration", "variable_declaration"}:
        if node.named_child_count != 1:
            return None
        node = node.named_children[0]
    if node.type in {"variable_declarator", "public_field_definition", "field_definition"}:
        value = node.child_by_field_name("value")
        if value and value.type in {"arrow_function", "function_expression"}:
            return node
    if node.type in {"function_definition", "class_definition", "function_declaration",
                     "generator_function_declaration", "method_definition", "class_declaration",
                     "abstract_class_declaration"}:
        return node
    return None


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
            node = definition(child)
            if node is None or child.start_point.row < start:
                continue
            identifier = node.child_by_field_name("name") or node.child_by_field_name("property")
            if identifier is None:
                continue
            first = child.start_point.row
            end = child.end_point.row + 1
            emit(start, first, kind, owner)
            name = identifier.text.decode("utf-8")
            if node.type in {"class_definition", "class_declaration", "abstract_class_declaration"}:
                qualified = f"{owner}.{name}" if owner else name
                split_scope(node.child_by_field_name("body"), first, end, qualified)
            else:
                emit(first, end, "method" if owner else "function", owner, name)
            start = end
        emit(start, stop, kind, owner)

    root = parse_source(path, text)
    if root is not None and not root.has_error:
        split_scope(root, 0, len(lines))
        return chunks
    # Invalid source is still useful for text search.
    emit(0, len(lines), "text")
    return chunks
