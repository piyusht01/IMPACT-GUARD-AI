"""JavaScript/TypeScript/JSX/TSX source analyzer using TypeScript Compiler API AST (with structured fallback)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.analyzers.python_analyzer import (
    ExtractedReference,
    ExtractedSymbol,
    FileAnalysisResult,
)
from app.core.config import settings
from app.core.security import sanitized_subprocess_env

_PARSER_SCRIPT = Path(__file__).resolve().parent / "ts_ast_parser.mjs"


def _find_typescript_module() -> Optional[Path]:
    candidates = [
        settings.REPO_ROOT / "frontend" / "node_modules" / "typescript",
        settings.REPO_ROOT / "vscode-extension" / "node_modules" / "typescript",
        settings.REPO_ROOT / "node_modules" / "typescript",
    ]
    for cand in candidates:
        if (cand / "lib" / "typescript.js").exists():
            return cand
    return None


def _language_for_ext(rel_path: str) -> str:
    lower = rel_path.lower()
    if lower.endswith(".tsx"):
        return "tsx"
    if lower.endswith(".ts"):
        return "typescript"
    if lower.endswith(".jsx"):
        return "jsx"
    return "javascript"


def _fallback_parse_js_ts(rel_path: str, content: str) -> FileAnalysisResult:
    """Structured deterministic fallback parser when Node/TypeScript runtime is unavailable."""
    lang = _language_for_ext(rel_path)
    norm = rel_path.replace("\\", "/")
    mod_name = re.sub(r"\.(tsx?|jsx?)$", "", norm, flags=re.IGNORECASE)
    lines = content.splitlines()

    result = FileAnalysisResult(file_path=norm, language=lang)
    result.symbols.append(
        ExtractedSymbol(
            name=Path(norm).name,
            qualified_name=mod_name,
            component_type="MODULE",
            language=lang,
            file_path=norm,
            start_line=1,
            end_line=max(1, len(lines)),
            start_col=0,
            end_col=0,
            evidence_source=f"js_fallback:{norm}:1",
            confidence="CONFIRMED",
        )
    )

    import_re = re.compile(r"""^\s*import\s+.*?\s+from\s+['"]([^'"]+)['"]""")
    func_re = re.compile(r"""^\s*(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s+([A-Za-z_]\w*)\s*\(([^)]*)\)""")
    arrow_re = re.compile(r"""^\s*(?:export\s+)?const\s+([A-Za-z_]\w*)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>""")
    class_re = re.compile(r"""^\s*(?:export\s+(?:default\s+)?)?class\s+([A-Za-z_]\w*)""")
    api_re = re.compile(r"""(?:fetch|axios\.\w+)\(\s*[`'"](/[^`'"]+)[`'"]""")

    active_owner = mod_name
    for idx, line in enumerate(lines, start=1):
        if m := import_re.match(line):
            result.references.append(
                ExtractedReference(
                    source_qualified_name=mod_name,
                    target_hint=m.group(1),
                    relationship_type="IMPORTS",
                    evidence_source=f"{norm}:{idx}",
                    confidence="CONFIRMED",
                    line_number=idx,
                )
            )
        elif m := func_re.match(line):
            name = m.group(1)
            qname = f"{mod_name}.{name}"
            active_owner = qname
            is_comp = lang in {"tsx", "jsx"} and name[0].isupper()
            result.symbols.append(
                ExtractedSymbol(
                    name=name,
                    qualified_name=qname,
                    component_type="REACT_COMPONENT" if is_comp else "FUNCTION",
                    language=lang,
                    file_path=norm,
                    start_line=idx,
                    end_line=idx,
                    start_col=0,
                    end_col=len(line),
                    signature=f"function {name}({m.group(2)})",
                    evidence_source=f"js_fallback:{norm}:{idx}",
                    confidence="CONFIRMED",
                )
            )
        elif m := arrow_re.match(line):
            name = m.group(1)
            qname = f"{mod_name}.{name}"
            active_owner = qname
            is_comp = lang in {"tsx", "jsx"} and name[0].isupper()
            result.symbols.append(
                ExtractedSymbol(
                    name=name,
                    qualified_name=qname,
                    component_type="REACT_COMPONENT" if is_comp else "FUNCTION",
                    language=lang,
                    file_path=norm,
                    start_line=idx,
                    end_line=idx,
                    start_col=0,
                    end_col=len(line),
                    signature=f"const {name} = ({m.group(2)}) => ...",
                    evidence_source=f"js_fallback:{norm}:{idx}",
                    confidence="CONFIRMED",
                )
            )
        elif m := class_re.match(line):
            name = m.group(1)
            qname = f"{mod_name}.{name}"
            active_owner = qname
            result.symbols.append(
                ExtractedSymbol(
                    name=name,
                    qualified_name=qname,
                    component_type="CLASS",
                    language=lang,
                    file_path=norm,
                    start_line=idx,
                    end_line=idx,
                    start_col=0,
                    end_col=len(line),
                    signature=f"class {name}",
                    evidence_source=f"js_fallback:{norm}:{idx}",
                    confidence="CONFIRMED",
                )
            )

        for api_m in api_re.finditer(line):
            url = re.sub(r"\$\{[^}]+\}", "{param}", api_m.group(1))
            result.references.append(
                ExtractedReference(
                    source_qualified_name=active_owner,
                    target_hint=url,
                    relationship_type="CALLS_API",
                    evidence_source=f"{norm}:{idx}",
                    confidence="INFERRED" if "{param}" in url else "CONFIRMED",
                    line_number=idx,
                )
            )

    return result


def analyze_js_ts_batch(files: List[Tuple[str, str]]) -> Dict[str, FileAnalysisResult]:
    """Analyze JS/TS/JSX/TSX files via TypeScript Compiler AST when available, else fallback."""
    if not files:
        return {}

    ts_mod = _find_typescript_module()
    if ts_mod and _PARSER_SCRIPT.exists():
        payload = {
            "typescriptPath": str(ts_mod),
            "files": [{"relPath": rel, "content": text} for rel, text in files],
        }
        try:
            proc = subprocess.run(
                ["node", str(_PARSER_SCRIPT)],
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                shell=False,
                env=sanitized_subprocess_env(),
            )
            if proc.returncode == 0 and proc.stdout.strip():
                parsed_list = json.loads(proc.stdout)
                results: Dict[str, FileAnalysisResult] = {}
                for item in parsed_list:
                    res = FileAnalysisResult(
                        file_path=item["file_path"],
                        language=item["language"],
                        symbols=[ExtractedSymbol(**s) for s in item.get("symbols", [])],
                        references=[
                            ExtractedReference(**r) for r in item.get("references", [])
                        ],
                    )
                    results[item["file_path"]] = res
                return results
        except Exception:
            pass

    return {
        rel.replace("\\", "/"): _fallback_parse_js_ts(rel, content)
        for rel, content in files
    }
