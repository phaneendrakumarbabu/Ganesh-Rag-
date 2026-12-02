import os
import re
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
import tree_sitter
from app.models.chunk import Chunk

# Optional native grammars
try:
    import tree_sitter_python
    HAS_PY = True
except ImportError:
    HAS_PY = False

try:
    import tree_sitter_typescript
    import tree_sitter_javascript
    HAS_TS = True
except ImportError:
    HAS_TS = False

try:
    import tree_sitter_go
    HAS_GO = True
except ImportError:
    HAS_GO = False

try:
    import tree_sitter_rust
    HAS_RUST = True
except ImportError:
    HAS_RUST = False

try:
    import tree_sitter_java
    HAS_JAVA = True
except ImportError:
    HAS_JAVA = False

try:
    import tree_sitter_cpp
    HAS_CPP = True
except ImportError:
    HAS_CPP = False


class LanguageParser(ABC):
    """Pluggable language-specific AST parser interface (§5, §6)."""

    @abstractmethod
    def can_handle(self, filepath: str) -> bool:
        pass

    @abstractmethod
    def parse_code(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        pass


def _extract_text(node: tree_sitter.Node, source_bytes: bytes) -> str:
    return source_bytes[node.start_byte:node.end_byte].decode("utf-8", "replace")


def _get_docstring_or_comments(node: tree_sitter.Node, lines: List[str]) -> str:
    start_line = node.start_point[0]
    comments: List[str] = []
    idx = start_line - 1
    while idx >= 0:
        line_str = lines[idx].strip()
        if line_str.startswith(("//", "#", "/*", "*")):
            comments.insert(0, line_str)
            idx -= 1
        else:
            break
    return "\n".join(comments)


class BaseTreeSitterLanguageParser(LanguageParser):
    def __init__(self, parser: Optional[tree_sitter.Parser], lang_name: str, extensions: Tuple[str, ...]):
        self.parser = parser
        self.lang_name = lang_name
        self.extensions = extensions

    def can_handle(self, filepath: str) -> bool:
        ext = os.path.splitext(filepath)[1].lower()
        return ext in self.extensions

    def _fallback_chunks(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str],
    ) -> List[Chunk]:
        lines = code.splitlines()
        if not lines:
            return []
        chunks = []
        chunk_size = 50
        overlap = 10
        total = len(lines)
        for i in range(0, total, chunk_size - overlap):
            end_idx = min(i + chunk_size, total)
            sub = lines[i:end_idx]
            chunks.append(
                Chunk.create(
                    source_type="code",
                    collection_id=collection_id,
                    repository_id=repository_id,
                    filepath=filepath,
                    filename=os.path.basename(filepath),
                    language=self.lang_name,
                    start_line=i + 1,
                    end_line=end_idx,
                    content="\n".join(sub),
                    parse_fallback=True,
                )
            )
            if end_idx == total:
                break
        return chunks


class GoParser(BaseTreeSitterLanguageParser):
    def __init__(self):
        p = None
        if HAS_GO:
            lang = tree_sitter.Language(tree_sitter_go.language())
            p = tree_sitter.Parser(lang)
        super().__init__(p, "go", (".go",))

    def parse_code(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        if not self.parser or not code.strip():
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        source_bytes = code.encode("utf-8")
        try:
            tree = self.parser.parse(source_bytes)
        except Exception:
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        lines = code.splitlines()
        chunks: List[Chunk] = []

        def traverse(node: tree_sitter.Node):
            if node.type in ("function_declaration", "method_declaration", "type_declaration"):
                name = "anonymous"
                for child in node.children:
                    if child.type in ("identifier", "type_identifier", "field_identifier"):
                        name = _extract_text(child, source_bytes)
                        break

                s_line = node.start_point[0] + 1
                e_line = node.end_point[0] + 1
                content = _extract_text(node, source_bytes)
                doc = _get_docstring_or_comments(node, lines)
                sym_type = "method" if node.type == "method_declaration" else ("type" if node.type == "type_declaration" else "function")

                cid = f"{collection_id}:{filepath}:{name}:L{s_line}-L{e_line}"
                chunks.append(
                    Chunk.create(
                        source_type="code",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=os.path.basename(filepath),
                        language="go",
                        symbol_name=name,
                        symbol_type=sym_type,
                        start_line=s_line,
                        end_line=e_line,
                        content=content,
                        parse_fallback=False,
                    )
                )
            for child in node.children:
                traverse(child)

        traverse(tree.root_node)
        return chunks if chunks else self._fallback_chunks(code, filepath, collection_id, repository_id)


class RustParser(BaseTreeSitterLanguageParser):
    def __init__(self):
        p = None
        if HAS_RUST:
            lang = tree_sitter.Language(tree_sitter_rust.language())
            p = tree_sitter.Parser(lang)
        super().__init__(p, "rust", (".rs",))

    def parse_code(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        if not self.parser or not code.strip():
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        source_bytes = code.encode("utf-8")
        try:
            tree = self.parser.parse(source_bytes)
        except Exception:
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        lines = code.splitlines()
        chunks: List[Chunk] = []

        def traverse(node: tree_sitter.Node):
            if node.type in ("function_item", "impl_item", "struct_item", "enum_item", "trait_item"):
                name = "anonymous"
                for child in node.children:
                    if child.type in ("identifier", "type_identifier"):
                        name = _extract_text(child, source_bytes)
                        break

                s_line = node.start_point[0] + 1
                e_line = node.end_point[0] + 1
                content = _extract_text(node, source_bytes)
                doc = _get_docstring_or_comments(node, lines)
                sym_type = node.type.replace("_item", "")

                chunks.append(
                    Chunk.create(
                        source_type="code",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=os.path.basename(filepath),
                        language="rust",
                        symbol_name=name,
                        symbol_type=sym_type,
                        start_line=s_line,
                        end_line=e_line,
                        content=content,
                        parse_fallback=False,
                    )
                )
            for child in node.children:
                traverse(child)

        traverse(tree.root_node)
        return chunks if chunks else self._fallback_chunks(code, filepath, collection_id, repository_id)


class JavaParser(BaseTreeSitterLanguageParser):
    def __init__(self):
        p = None
        if HAS_JAVA:
            lang = tree_sitter.Language(tree_sitter_java.language())
            p = tree_sitter.Parser(lang)
        super().__init__(p, "java", (".java",))

    def parse_code(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        if not self.parser or not code.strip():
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        source_bytes = code.encode("utf-8")
        try:
            tree = self.parser.parse(source_bytes)
        except Exception:
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        lines = code.splitlines()
        chunks: List[Chunk] = []

        def traverse(node: tree_sitter.Node):
            if node.type in ("method_declaration", "class_declaration", "interface_declaration"):
                name = "anonymous"
                for child in node.children:
                    if child.type == "identifier":
                        name = _extract_text(child, source_bytes)
                        break

                s_line = node.start_point[0] + 1
                e_line = node.end_point[0] + 1
                content = _extract_text(node, source_bytes)
                doc = _get_docstring_or_comments(node, lines)
                sym_type = "method" if node.type == "method_declaration" else "class"

                chunks.append(
                    Chunk.create(
                        source_type="code",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=os.path.basename(filepath),
                        language="java",
                        symbol_name=name,
                        symbol_type=sym_type,
                        start_line=s_line,
                        end_line=e_line,
                        content=content,
                        parse_fallback=False,
                    )
                )
            for child in node.children:
                traverse(child)

        traverse(tree.root_node)
        return chunks if chunks else self._fallback_chunks(code, filepath, collection_id, repository_id)


class CppParser(BaseTreeSitterLanguageParser):
    def __init__(self):
        p = None
        if HAS_CPP:
            lang = tree_sitter.Language(tree_sitter_cpp.language())
            p = tree_sitter.Parser(lang)
        super().__init__(p, "cpp", (".cpp", ".c", ".h", ".hpp", ".cc", ".cxx"))

    def parse_code(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        if not self.parser or not code.strip():
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        source_bytes = code.encode("utf-8")
        try:
            tree = self.parser.parse(source_bytes)
        except Exception:
            return self._fallback_chunks(code, filepath, collection_id, repository_id)

        lines = code.splitlines()
        chunks: List[Chunk] = []

        def traverse(node: tree_sitter.Node):
            if node.type in ("function_definition", "class_specifier", "struct_specifier", "namespace_definition"):
                name = "anonymous"
                for child in node.children:
                    if child.type in ("type_identifier", "identifier", "field_identifier"):
                        name = _extract_text(child, source_bytes)
                        break

                s_line = node.start_point[0] + 1
                e_line = node.end_point[0] + 1
                content = _extract_text(node, source_bytes)
                doc = _get_docstring_or_comments(node, lines)
                sym_type = "function" if node.type == "function_definition" else "class"

                chunks.append(
                    Chunk.create(
                        source_type="code",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=os.path.basename(filepath),
                        language="cpp",
                        symbol_name=name,
                        symbol_type=sym_type,
                        start_line=s_line,
                        end_line=e_line,
                        content=content,
                        parse_fallback=False,
                    )
                )
            for child in node.children:
                traverse(child)

        traverse(tree.root_node)
        return chunks if chunks else self._fallback_chunks(code, filepath, collection_id, repository_id)


class MultiLanguageParser:
    """Pluggable dispatcher for Python, TS, Go, Rust, Java, C/C++ AST parsers."""

    def __init__(self):
        from app.ingestion.tree_sitter_parser import TreeSitterParser
        self.legacy_ts_parser = TreeSitterParser()
        self.go_parser = GoParser()
        self.rust_parser = RustParser()
        self.java_parser = JavaParser()
        self.cpp_parser = CppParser()

    def parse_code(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
        language: Optional[str] = None,
    ) -> List[Chunk]:
        ext = os.path.splitext(filepath)[1].lower()

        if self.go_parser.can_handle(filepath) or language == "go":
            return self.go_parser.parse_code(code, filepath, collection_id, repository_id)
        if self.rust_parser.can_handle(filepath) or language == "rust":
            return self.rust_parser.parse_code(code, filepath, collection_id, repository_id)
        if self.java_parser.can_handle(filepath) or language == "java":
            return self.java_parser.parse_code(code, filepath, collection_id, repository_id)
        if self.cpp_parser.can_handle(filepath) or language in ("c", "cpp"):
            return self.cpp_parser.parse_code(code, filepath, collection_id, repository_id)

        # Python / JS / TS / TSX via TreeSitterParser
        detected_lang = language or ("python" if ext == ".py" else ("tsx" if ext in (".tsx", ".jsx") else "typescript"))
        return self.legacy_ts_parser.parse_code(
            code=code,
            language=detected_lang,
            filepath=filepath,
            collection_id=collection_id,
            repository_id=repository_id,
        )


multi_language_parser = MultiLanguageParser()
