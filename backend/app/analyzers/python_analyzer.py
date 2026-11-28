"""AST-based Python source analyzer for symbols, routes, imports, calls, and DB operations."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ExtractedSymbol:
    name: str
    qualified_name: str
    component_type: str  # MODULE | CLASS | FUNCTION | API_ROUTE | DB_MODEL
    language: str
    file_path: str
    start_line: int
    end_line: int
    start_col: int
    end_col: int
    signature: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    evidence_source: str = "python_ast"
    confidence: str = "CONFIRMED"


@dataclass
class ExtractedReference:
    source_qualified_name: str
    target_hint: str
    relationship_type: str  # IMPORTS | CALLS | CALLS_API | DB_OPERATION | INHERITS
    evidence_source: str
    confidence: str = "CONFIRMED"
    line_number: int = 1


@dataclass
class FileAnalysisResult:
    file_path: str
    language: str
    symbols: List[ExtractedSymbol] = field(default_factory=list)
    references: List[ExtractedReference] = field(default_factory=list)
    parse_error: Optional[str] = None


_HTTP_DECORATOR_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}
_DB_CALL_NAMES = {
    "execute",
    "executemany",
    "query",
    "scalars",
    "scalar",
    "commit",
    "rollback",
    "flush",
    "add",
    "delete",
    "fetchone",
    "fetchall",
    "filter",
    "filter_by",
}


def _module_name_from_relpath(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/")
    if norm.endswith("/__init__.py"):
        norm = norm[: -len("/__init__.py")]
    elif norm.endswith(".py"):
        norm = norm[: -len(".py")]
    return norm.replace("/", ".")


def _format_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args = [a.arg for a in node.args.posonlyargs + node.args.args]
    if node.args.vararg:
        args.append(f"*{node.args.vararg.arg}")
    for a in node.args.kwonlyargs:
        args.append(a.arg)
    if node.args.kwarg:
        args.append(f"**{node.args.kwarg.arg}")
    prefix = "async def " if isinstance(node, ast.AsyncFunctionDef) else "def "
    return f"{prefix}{node.name}({', '.join(args)})"


def _extract_route_decorator(
    dec: ast.expr,
) -> Optional[tuple[str, str]]:
    """Detect FastAPI/Flask route decorators like @router.get('/users') or @app.post(...)."""
    if not isinstance(dec, ast.Call):
        return None
    func = dec.func
    if not isinstance(func, ast.Attribute):
        return None
    method = func.attr.lower()
    if method not in _HTTP_DECORATOR_METHODS and method != "route":
        return None
    if dec.args and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str):
        return (method.upper(), dec.args[0].value)
    return None


def _get_call_name(node: ast.Call) -> Optional[str]:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        parts = []
        curr: ast.expr = node.func
        while isinstance(curr, ast.Attribute):
            parts.append(curr.attr)
            curr = curr.value
        if isinstance(curr, ast.Name):
            parts.append(curr.id)
        return ".".join(reversed(parts))
    return None


def analyze_python_file(rel_path: str, source_text: str) -> FileAnalysisResult:
    """Analyze a Python source file using the built-in ast module."""
    result = FileAnalysisResult(file_path=rel_path, language="python")
    mod_name = _module_name_from_relpath(rel_path)

    try:
        tree = ast.parse(source_text, filename=rel_path)
    except SyntaxError as exc:
        result.parse_error = f"SyntaxError at line {exc.lineno}: {exc.msg}"
        result.symbols.append(
            ExtractedSymbol(
                name=Path(rel_path).name,
                qualified_name=mod_name,
                component_type="MODULE",
                language="python",
                file_path=rel_path,
                start_line=1,
                end_line=max(1, len(source_text.splitlines())),
                start_col=0,
                end_col=0,
                metadata={"parse_error": result.parse_error},
                evidence_source=f"python_ast:{rel_path}",
                confidence="CONFIRMED",
            )
        )
        return result

    total_lines = max(1, len(source_text.splitlines()))
    result.symbols.append(
        ExtractedSymbol(
            name=Path(rel_path).name,
            qualified_name=mod_name,
            component_type="MODULE",
            language="python",
            file_path=rel_path,
            start_line=1,
            end_line=total_lines,
            start_col=0,
            end_col=0,
            evidence_source=f"python_ast:{rel_path}:1",
            confidence="CONFIRMED",
        )
    )

    router_prefix = ""
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if (
                isinstance(node.value, ast.Call)
                and _get_call_name(node.value) in {"APIRouter", "fastapi.APIRouter"}
            ):
                for kw in node.value.keywords:
                    if (
                        kw.arg == "prefix"
                        and isinstance(kw.value, ast.Constant)
                        and isinstance(kw.value.value, str)
                    ):
                        router_prefix = kw.value.value

    def visit_scope(stmts: List[ast.stmt], scope_qname: str) -> None:
        for stmt in stmts:
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    result.references.append(
                        ExtractedReference(
                            source_qualified_name=scope_qname,
                            target_hint=alias.name,
                            relationship_type="IMPORTS",
                            evidence_source=f"{rel_path}:{stmt.lineno}",
                            confidence="CONFIRMED",
                            line_number=stmt.lineno,
                        )
                    )
            elif isinstance(stmt, ast.ImportFrom):
                base_mod = stmt.module or ""
                if stmt.level > 0:
                    parent_parts = mod_name.split(".")[: -stmt.level]
                    if base_mod:
                        resolved_mod = ".".join(parent_parts + [base_mod]) if parent_parts else base_mod
                    else:
                        resolved_mod = ".".join(parent_parts)
                else:
                    resolved_mod = base_mod
                for alias in stmt.names:
                    hint = f"{resolved_mod}.{alias.name}" if resolved_mod else alias.name
                    result.references.append(
                        ExtractedReference(
                            source_qualified_name=scope_qname,
                            target_hint=hint,
                            relationship_type="IMPORTS",
                            evidence_source=f"{rel_path}:{stmt.lineno}",
                            confidence="CONFIRMED",
                            line_number=stmt.lineno,
                        )
                    )
            elif isinstance(stmt, ast.ClassDef):
                cls_qname = f"{scope_qname}.{stmt.name}"
                bases = [ast.unparse(b) for b in stmt.bases]
                is_db_model = any(
                    b in {"Base", "DeclarativeBase", "models.Model", "SQLModel"}
                    for b in bases
                )
                result.symbols.append(
                    ExtractedSymbol(
                        name=stmt.name,
                        qualified_name=cls_qname,
                        component_type="DB_MODEL" if is_db_model else "CLASS",
                        language="python",
                        file_path=rel_path,
                        start_line=stmt.lineno,
                        end_line=stmt.end_lineno or stmt.lineno,
                        start_col=stmt.col_offset,
                        end_col=stmt.end_col_offset or 0,
                        signature=f"class {stmt.name}({', '.join(bases)})" if bases else f"class {stmt.name}",
                        metadata={"bases": bases},
                        evidence_source=f"python_ast:{rel_path}:{stmt.lineno}",
                        confidence="CONFIRMED",
                    )
                )
                for base in bases:
                    result.references.append(
                        ExtractedReference(
                            source_qualified_name=cls_qname,
                            target_hint=base,
                            relationship_type="INHERITS",
                            evidence_source=f"{rel_path}:{stmt.lineno}",
                            confidence="CONFIRMED",
                            line_number=stmt.lineno,
                        )
                    )
                visit_scope(stmt.body, cls_qname)

            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_qname = f"{scope_qname}.{stmt.name}"
                route_info = None
                for dec in stmt.decorator_list:
                    route_info = _extract_route_decorator(dec)
                    if route_info:
                        break

                comp_type = "API_ROUTE" if route_info else "FUNCTION"
                meta: Dict[str, Any] = {}
                if route_info:
                    http_method, sub_path = route_info
                    full_path = f"{router_prefix.rstrip('/')}/{sub_path.lstrip('/')}" if router_prefix else sub_path
                    if not full_path.startswith("/"):
                        full_path = "/" + full_path
                    meta["http_method"] = http_method
                    meta["route_path"] = full_path

                result.symbols.append(
                    ExtractedSymbol(
                        name=stmt.name,
                        qualified_name=fn_qname,
                        component_type=comp_type,
                        language="python",
                        file_path=rel_path,
                        start_line=stmt.lineno,
                        end_line=stmt.end_lineno or stmt.lineno,
                        start_col=stmt.col_offset,
                        end_col=stmt.end_col_offset or 0,
                        signature=_format_signature(stmt),
                        metadata=meta,
                        evidence_source=f"python_ast:{rel_path}:{stmt.lineno}",
                        confidence="CONFIRMED",
                    )
                )

                # Walk body for calls and DB operations
                for inner in ast.walk(stmt):
                    if isinstance(inner, ast.Call):
                        call_name = _get_call_name(inner)
                        if not call_name:
                            continue
                        tail = call_name.split(".")[-1]
                        if tail in _DB_CALL_NAMES or any(
                            db_tok in call_name.lower()
                            for db_tok in ("db.", "session.", "cursor.", "sqlite", "repository")
                        ):
                            result.references.append(
                                ExtractedReference(
                                    source_qualified_name=fn_qname,
                                    target_hint=call_name,
                                    relationship_type="DB_OPERATION",
                                    evidence_source=f"{rel_path}:{inner.lineno}",
                                    confidence="CONFIRMED" if tail in _DB_CALL_NAMES else "INFERRED",
                                    line_number=inner.lineno,
                                )
                            )
                        else:
                            result.references.append(
                                ExtractedReference(
                                    source_qualified_name=fn_qname,
                                    target_hint=call_name,
                                    relationship_type="CALLS",
                                    evidence_source=f"{rel_path}:{inner.lineno}",
                                    confidence="INFERRED",
                                    line_number=inner.lineno,
                                )
                            )
                visit_scope(stmt.body, fn_qname)

    visit_scope(tree.body, mod_name)
    return result
