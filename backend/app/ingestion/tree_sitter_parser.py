from typing import List, Optional, Tuple
import tree_sitter
import tree_sitter_python
import tree_sitter_javascript
import tree_sitter_typescript

from app.models.chunk import Chunk


class TreeSitterParser:
    def __init__(self):
        self.py_lang = tree_sitter.Language(tree_sitter_python.language())
        self.py_parser = tree_sitter.Parser(self.py_lang)

        self.js_lang = tree_sitter.Language(tree_sitter_javascript.language())
        self.js_parser = tree_sitter.Parser(self.js_lang)

        self.ts_lang = tree_sitter.Language(tree_sitter_typescript.language_typescript())
        self.ts_parser = tree_sitter.Parser(self.ts_lang)

        self.tsx_lang = tree_sitter.Language(tree_sitter_typescript.language_tsx())
        self.tsx_parser = tree_sitter.Parser(self.tsx_lang)

    def _get_parser_and_lang(self, language: str) -> Tuple[Optional[tree_sitter.Parser], Optional[str]]:
        lang_lower = language.lower()
        if lang_lower == "python" or lang_lower.endswith(".py"):
            return self.py_parser, "python"
        elif lang_lower in ("tsx",) or lang_lower.endswith(".tsx") or lang_lower.endswith(".jsx"):
            return self.tsx_parser, "tsx"
        elif lang_lower in ("javascript", "js") or lang_lower.endswith(".js"):
            return self.js_parser, "javascript"
        elif lang_lower in ("typescript", "ts") or lang_lower.endswith(".ts"):
            return self.ts_parser, "typescript"
        return None, None

    def parse_code(
        self,
        code: str,
        language: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        """Parse source code into AST-aligned chunks."""
        parser, canonical_lang = self._get_parser_and_lang(language)
        if not parser or not code.strip():
            return self._fallback_line_chunks(
                code=code,
                filepath=filepath,
                collection_id=collection_id,
                repository_id=repository_id,
                language=language,
                parse_fallback=True,
            )

        source_bytes = code.encode("utf-8")
        try:
            tree = parser.parse(source_bytes)
            if tree.root_node.has_error:
                # If tree has critical parse error, fallback with flag
                pass
        except Exception:
            return self._fallback_line_chunks(
                code=code,
                filepath=filepath,
                collection_id=collection_id,
                repository_id=repository_id,
                language=canonical_lang,
                parse_fallback=True,
            )

        lines = code.splitlines()
        chunks: List[Chunk] = []

        if canonical_lang == "python":
            chunks = self._extract_python_chunks(
                tree=tree,
                lines=lines,
                source_bytes=source_bytes,
                filepath=filepath,
                collection_id=collection_id,
                repository_id=repository_id,
            )
        else:
            chunks = self._extract_js_ts_chunks(
                tree=tree,
                lines=lines,
                source_bytes=source_bytes,
                filepath=filepath,
                collection_id=collection_id,
                repository_id=repository_id,
                language=canonical_lang or "typescript",
            )

        if not chunks:
            chunks = self._fallback_line_chunks(
                code=code,
                filepath=filepath,
                collection_id=collection_id,
                repository_id=repository_id,
                language=canonical_lang or language,
                parse_fallback=False,
            )

        return chunks

    def _get_node_name(self, node: tree_sitter.Node, source_bytes: bytes) -> Optional[str]:
        for child in node.children:
            if child.type in ("identifier", "name", "type_identifier"):
                return source_bytes[child.start_byte : child.end_byte].decode("utf-8", errors="replace")
            if child.type == "variable_declarator":
                for sub in child.children:
                    if sub.type in ("identifier", "name", "type_identifier"):
                        return source_bytes[sub.start_byte : sub.end_byte].decode("utf-8", errors="replace")
        return None

    def _extract_python_chunks(
        self,
        tree: tree_sitter.Tree,
        lines: List[str],
        source_bytes: bytes,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str],
    ) -> List[Chunk]:
        chunks: List[Chunk] = []
        root = tree.root_node
        covered_lines = set()

        # Step 1: Module header / imports
        header_nodes = []
        for child in root.children:
            if child.type in ("import_statement", "import_from_statement", "comment", "expression_statement"):
                header_nodes.append(child)
            else:
                break

        if header_nodes:
            s_line = header_nodes[0].start_point[0] + 1
            e_line = header_nodes[-1].end_point[0] + 1
            content = "\n".join(lines[s_line - 1 : e_line])
            if content.strip():
                chunks.append(
                    Chunk.create(
                        source_type="code",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=filepath.split("/")[-1],
                        language="python",
                        start_line=s_line,
                        end_line=e_line,
                        symbol_name="module_header",
                        symbol_type="module_header",
                        content=content,
                        parse_fallback=False,
                    )
                )
                for ln in range(s_line, e_line + 1):
                    covered_lines.add(ln)

        # Step 2: Functions, Classes, and decorated definitions
        for child in root.children:
            node = child
            is_decorated = False
            if node.type == "decorated_definition":
                is_decorated = True
                # The actual definition is typically the last child
                inner = node.children[-1]
            else:
                inner = node

            if inner.type in ("function_definition", "class_definition"):
                s_line = node.start_point[0] + 1
                e_line = node.end_point[0] + 1
                sym_type = "class" if inner.type == "class_definition" else "function"
                sym_name = self._get_node_name(inner, source_bytes) or "anonymous"

                # If class, also inspect methods for nested chunks if class is large
                class_lines_count = e_line - s_line + 1
                if sym_type == "class" and class_lines_count > 60:
                    # Create class header chunk
                    class_body = next((c for c in inner.children if c.type == "block"), None)
                    class_header_end = class_body.start_point[0] + 1 if class_body else s_line + 5
                    class_header_end = min(class_header_end, e_line)
                    header_content = "\n".join(lines[s_line - 1 : class_header_end])

                    chunks.append(
                        Chunk.create(
                            source_type="code",
                            collection_id=collection_id,
                            repository_id=repository_id,
                            filepath=filepath,
                            filename=filepath.split("/")[-1],
                            language="python",
                            start_line=s_line,
                            end_line=class_header_end,
                            symbol_name=sym_name,
                            symbol_type="class_declaration",
                            content=header_content,
                            parse_fallback=False,
                        )
                    )
                    for ln in range(s_line, class_header_end + 1):
                        covered_lines.add(ln)

                    # Extract methods inside class body
                    if class_body:
                        for body_child in class_body.children:
                            m_node = body_child
                            m_inner = m_node.children[-1] if m_node.type == "decorated_definition" else m_node
                            if m_inner.type == "function_definition":
                                m_s = m_node.start_point[0] + 1
                                m_e = m_node.end_point[0] + 1
                                m_name = self._get_node_name(m_inner, source_bytes) or "anonymous"
                                m_content = "\n".join(lines[m_s - 1 : m_e])

                                chunks.append(
                                    Chunk.create(
                                        source_type="code",
                                        collection_id=collection_id,
                                        repository_id=repository_id,
                                        filepath=filepath,
                                        filename=filepath.split("/")[-1],
                                        language="python",
                                        start_line=m_s,
                                        end_line=m_e,
                                        symbol_name=f"{sym_name}.{m_name}",
                                        symbol_type="method",
                                        content=m_content,
                                        parse_fallback=False,
                                    )
                                )
                                for ln in range(m_s, m_e + 1):
                                    covered_lines.add(ln)
                else:
                    # Standard function or concise class
                    content = "\n".join(lines[s_line - 1 : e_line])
                    chunks.append(
                        Chunk.create(
                            source_type="code",
                            collection_id=collection_id,
                            repository_id=repository_id,
                            filepath=filepath,
                            filename=filepath.split("/")[-1],
                            language="python",
                            start_line=s_line,
                            end_line=e_line,
                            symbol_name=sym_name,
                            symbol_type=sym_type,
                            content=content,
                            parse_fallback=False,
                        )
                    )
                    for ln in range(s_line, e_line + 1):
                        covered_lines.add(ln)

        # Merge any uncovered adjacent statements
        uncovered = [i + 1 for i in range(len(lines)) if (i + 1) not in covered_lines and lines[i].strip()]
        if uncovered:
            current_group: List[int] = []
            for ln in uncovered:
                if not current_group or ln == current_group[-1] + 1:
                    current_group.append(ln)
                else:
                    self._add_residual_chunk(current_group, lines, chunks, filepath, collection_id, repository_id, "python")
                    current_group = [ln]
            if current_group:
                self._add_residual_chunk(current_group, lines, chunks, filepath, collection_id, repository_id, "python")

        return sorted(chunks, key=lambda c: c.start_line or 0)

    def _extract_js_ts_chunks(
        self,
        tree: tree_sitter.Tree,
        lines: List[str],
        source_bytes: bytes,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str],
        language: str,
    ) -> List[Chunk]:
        chunks: List[Chunk] = []
        root = tree.root_node
        covered_lines = set()

        for child in root.children:
            node = child
            # Unwrap export statements
            if node.type in ("export_statement", "export_default_declaration"):
                inner = node.children[-1] if len(node.children) > 1 else node
            else:
                inner = node

            sym_type = None
            if inner.type in ("function_declaration", "generator_function_declaration"):
                sym_type = "function"
            elif inner.type == "class_declaration":
                sym_type = "class"
            elif inner.type == "interface_declaration":
                sym_type = "interface"
            elif inner.type == "type_alias_declaration":
                sym_type = "type_alias"
            elif inner.type == "enum_declaration":
                sym_type = "enum"
            elif inner.type in ("lexical_declaration", "variable_declaration"):
                # Check for arrow function: const myFunc = () => {}
                text = source_bytes[inner.start_byte : inner.end_byte].decode("utf-8", errors="replace")
                if "=>" in text or "function" in text:
                    sym_type = "function"
                else:
                    sym_type = "declaration"

            if sym_type:
                s_line = node.start_point[0] + 1
                e_line = node.end_point[0] + 1
                sym_name = self._get_node_name(inner, source_bytes) or "anonymous"

                # If large component or function (> 80 lines), split into overlapping windows
                if e_line - s_line > 80:
                    win_size = 60
                    overlap = 15
                    curr_s = s_line
                    while curr_s <= e_line:
                        curr_e = min(curr_s + win_size - 1, e_line)
                        win_content = "\n".join(lines[curr_s - 1 : curr_e])
                        if win_content.strip():
                            chunks.append(
                                Chunk.create(
                                    source_type="code",
                                    collection_id=collection_id,
                                    repository_id=repository_id,
                                    filepath=filepath,
                                    filename=filepath.split("/")[-1],
                                    language=language,
                                    start_line=curr_s,
                                    end_line=curr_e,
                                    symbol_name=f"{sym_name}#L{curr_s}-L{curr_e}",
                                    symbol_type=sym_type,
                                    content=win_content,
                                    parse_fallback=False,
                                )
                            )
                        if curr_e == e_line:
                            break
                        curr_s += (win_size - overlap)
                else:
                    content = "\n".join(lines[s_line - 1 : e_line])
                    chunks.append(
                        Chunk.create(
                            source_type="code",
                            collection_id=collection_id,
                            repository_id=repository_id,
                            filepath=filepath,
                            filename=filepath.split("/")[-1],
                            language=language,
                            start_line=s_line,
                            end_line=e_line,
                            symbol_name=sym_name,
                            symbol_type=sym_type,
                            content=content,
                            parse_fallback=False,
                        )
                    )
                for ln in range(s_line, e_line + 1):
                    covered_lines.add(ln)

        # Merge uncovered items
        uncovered = [i + 1 for i in range(len(lines)) if (i + 1) not in covered_lines and lines[i].strip()]
        if uncovered:
            current_group: List[int] = []
            for ln in uncovered:
                if not current_group or ln == current_group[-1] + 1:
                    current_group.append(ln)
                else:
                    self._add_residual_chunk(current_group, lines, chunks, filepath, collection_id, repository_id, language)
                    current_group = [ln]
            if current_group:
                self._add_residual_chunk(current_group, lines, chunks, filepath, collection_id, repository_id, language)

        return sorted(chunks, key=lambda c: c.start_line or 0)

    def _add_residual_chunk(
        self,
        group: List[int],
        lines: List[str],
        chunks: List[Chunk],
        filepath: str,
        collection_id: str,
        repository_id: Optional[str],
        language: str,
    ):
        s_line = group[0]
        e_line = group[-1]
        content = "\n".join(lines[s_line - 1 : e_line])
        stripped = content.strip()
        # Filter trivial single-line export default or lone braces
        if stripped.startswith("export default ") and len(stripped.splitlines()) <= 2:
            return
        if len(stripped) < 25:
            return

        chunks.append(
            Chunk.create(
                source_type="code",
                collection_id=collection_id,
                repository_id=repository_id,
                filepath=filepath,
                filename=filepath.split("/")[-1],
                language=language,
                start_line=s_line,
                end_line=e_line,
                symbol_name="statements",
                symbol_type="code_block",
                content=content,
                parse_fallback=False,
            )
        )

    def _fallback_line_chunks(
        self,
        code: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str],
        language: str,
        parse_fallback: bool = True,
        window_size: int = 50,
        overlap: int = 5,
    ) -> List[Chunk]:
        """Sliding line window fallback when tree-sitter cannot structure parse."""
        lines = code.splitlines()
        if not lines:
            return []

        chunks: List[Chunk] = []
        total_lines = len(lines)
        idx = 0

        while idx < total_lines:
            s_line = idx + 1
            e_line = min(idx + window_size, total_lines)
            content = "\n".join(lines[s_line - 1 : e_line])

            if content.strip():
                chunks.append(
                    Chunk.create(
                        source_type="code",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=filepath.split("/")[-1],
                        language=language,
                        start_line=s_line,
                        end_line=e_line,
                        symbol_name=f"lines_{s_line}_{e_line}",
                        symbol_type="line_window",
                        content=content,
                        parse_fallback=parse_fallback,
                    )
                )

            if e_line == total_lines:
                break
            idx += window_size - overlap

        return chunks
