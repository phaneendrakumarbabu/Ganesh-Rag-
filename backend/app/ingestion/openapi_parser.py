import json
from typing import Any, Dict, List, Optional, Tuple
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap
from app.models.chunk import Chunk


class OpenAPIParser:
    def __init__(self):
        self.yaml = YAML()
        self.yaml.preserve_quotes = True

    def parse_openapi(
        self,
        raw_content: str,
        filepath: str,
        collection_id: str,
        repository_id: Optional[str] = None,
    ) -> List[Chunk]:
        """Parse OpenAPI 3.x document (YAML or JSON) into operational & schema chunks."""
        is_json = filepath.endswith(".json") or raw_content.lstrip().startswith("{")
        data: Dict[str, Any] = {}
        lines = raw_content.splitlines()

        if is_json:
            try:
                data = json.loads(raw_content)
            except Exception:
                return []
        else:
            try:
                data = self.yaml.load(raw_content) or {}
            except Exception:
                # Fallback to json if ruamel fails
                try:
                    data = json.loads(raw_content)
                    is_json = True
                except Exception:
                    return []

        if not isinstance(data, dict):
            return []

        # Validate that it is indeed OpenAPI/Swagger
        if not ("openapi" in data or "swagger" in data or "paths" in data):
            return []

        chunks: List[Chunk] = []
        components = data.get("components", {}) or {}
        schemas = components.get("schemas", {}) or {}

        # Parse paths & operations
        paths = data.get("paths", {}) or {}
        for path_str, path_item in paths.items():
            if not isinstance(path_item, dict):
                continue

            for method in ("get", "post", "put", "delete", "patch", "options", "head", "trace"):
                op = path_item.get(method)
                if not isinstance(op, dict):
                    continue

                method_upper = method.upper()
                op_id = op.get("operationId") or f"{method_upper} {path_str}"
                summary = op.get("summary", "")
                description = op.get("description", "")
                params = op.get("parameters", [])
                request_body = op.get("requestBody", {})
                responses = op.get("responses", {})

                # Inline schemas up to depth <= 2
                inlined_request = self._inline_refs(request_body, schemas, depth=0, max_depth=2)
                inlined_responses = self._inline_refs(responses, schemas, depth=0, max_depth=2)

                # Find line range in source
                start_l, end_l = self._find_operation_line_range(
                    lines=lines,
                    path=path_str,
                    method=method,
                    is_json=is_json,
                    path_item=path_item,
                )

                # Formulate structured text
                content_lines = [
                    f"ENDPOINT: {method_upper} {path_str}",
                    f"SUMMARY: {summary}" if summary else "",
                    f"DESCRIPTION: {description}" if description else "",
                    f"PARAMETERS: {json.dumps(params, indent=2)}" if params else "",
                    f"REQUEST_BODY: {json.dumps(inlined_request, indent=2)}" if inlined_request else "",
                    f"RESPONSES: {json.dumps(inlined_responses, indent=2)}" if inlined_responses else "",
                ]
                content = "\n".join(l for l in content_lines if l.strip())

                chunks.append(
                    Chunk.create(
                        source_type="openapi",
                        collection_id=collection_id,
                        repository_id=repository_id,
                        filepath=filepath,
                        filename=filepath.split("/")[-1],
                        language="json" if is_json else "yaml",
                        start_line=start_l,
                        end_line=end_l,
                        symbol_name=f"{method_upper} {path_str}",
                        symbol_type="openapi_endpoint",
                        content=content,
                        header_override=f"{filepath} · openapi_endpoint {method_upper} {path_str}",
                    )
                )

        # Parse component schemas
        for schema_name, schema_body in schemas.items():
            if not isinstance(schema_body, dict):
                continue

            start_l, end_l = self._find_schema_line_range(
                lines=lines,
                schema_name=schema_name,
            )

            content = (
                f"SCHEMA: {schema_name}\n"
                f"DETAILS:\n{json.dumps(schema_body, indent=2)}"
            )

            chunks.append(
                Chunk.create(
                    source_type="openapi",
                    collection_id=collection_id,
                    repository_id=repository_id,
                    filepath=filepath,
                    filename=filepath.split("/")[-1],
                    language="json" if is_json else "yaml",
                    start_line=start_l,
                    end_line=end_l,
                    symbol_name=schema_name,
                    symbol_type="openapi_schema",
                    content=content,
                    header_override=f"{filepath} · openapi_schema {schema_name}",
                )
            )

        return chunks

    def _inline_refs(self, obj: Any, schemas: Dict[str, Any], depth: int, max_depth: int) -> Any:
        if depth > max_depth or not isinstance(obj, (dict, list)):
            return obj

        if isinstance(obj, list):
            return [self._inline_refs(item, schemas, depth, max_depth) for item in obj]

        res: Dict[str, Any] = {}
        for k, v in obj.items():
            if k == "$ref" and isinstance(v, str) and v.startswith("#/components/schemas/"):
                ref_name = v.split("/")[-1]
                target_schema = schemas.get(ref_name)
                if isinstance(target_schema, dict):
                    inlined = self._inline_refs(target_schema, schemas, depth + 1, max_depth)
                    res["_inlined_ref"] = ref_name
                    res.update(inlined)
                    continue
            res[k] = self._inline_refs(v, schemas, depth, max_depth)
        return res

    def _find_operation_line_range(
        self,
        lines: List[str],
        path: str,
        method: str,
        is_json: bool,
        path_item: Any,
    ) -> Tuple[int, int]:
        """Locate starting and ending line number of the operation block."""
        # Check ruamel CommentedMap line mark if available
        if isinstance(path_item, CommentedMap) and hasattr(path_item, "lc"):
            line_col = path_item.lc.data.get(method)
            if line_col:
                start = line_col[0] + 1
                return start, min(start + 30, len(lines))

        # Fallback text search for path and method
        for i, line in enumerate(lines):
            if path in line:
                for j in range(i, min(i + 50, len(lines))):
                    if method.lower() in lines[j].lower():
                        return j + 1, min(j + 30, len(lines))

        return 1, min(30, len(lines))

    def _find_schema_line_range(self, lines: List[str], schema_name: str) -> Tuple[int, int]:
        for i, line in enumerate(lines):
            if schema_name in line:
                return i + 1, min(i + 40, len(lines))
        return 1, min(40, len(lines))
