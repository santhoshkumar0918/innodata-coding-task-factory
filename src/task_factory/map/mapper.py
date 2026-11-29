"""Stage 2: AST-based extraction of public APIs and extension points."""

from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class SymbolInfo:
    """Public function or class extracted from source."""

    module: str
    kind: str  # "class" | "function" | "method"
    name: str
    qualname: str
    signature: str
    docstring: str
    lineno: int


@dataclass(frozen=True)
class RepoMap:
    """Structured inventory of a Python package's public API."""

    package_root: str
    modules: list[str]
    symbols: list[SymbolInfo]
    extension_buckets: dict[str, list[str]] = field(default_factory=dict)


def _format_args(args: ast.arguments) -> str:
    parts: list[str] = []
    for a in args.posonlyargs:
        parts.append(a.arg)
    if args.posonlyargs:
        parts.append("/")
    for a in args.args:
        parts.append(a.arg)
    if args.vararg:
        parts.append(f"*{args.vararg.arg}")
    elif args.kwonlyargs:
        parts.append("*")
    for a in args.kwonlyargs:
        parts.append(a.arg)
    if args.kwarg:
        parts.append(f"**{args.kwarg.arg}")
    return f"({', '.join(parts)})"


def _bucket_symbol(module: str, qualname: str) -> str:
    lower = f"{module}.{qualname}".lower()
    if "formatting" in lower or "help" in lower or "format_" in lower:
        return "output_formatting"
    if "shell_completion" in lower or "complete" in lower:
        return "feature_interaction"
    if "types" in lower or "convert" in lower or "validate" in lower:
        return "validation_semantics"
    if "context" in lower or "default" in lower or "envvar" in lower:
        return "config_defaults"
    return "new_rule"


def map_python_package(pkg_dir: Path, out_path: Path | None = None) -> RepoMap:
    """Parse all `.py` files under `pkg_dir` and extract public API symbols."""
    if not pkg_dir.exists():
        raise FileNotFoundError(f"Package directory not found: {pkg_dir}")

    modules: list[str] = []
    symbols: list[SymbolInfo] = []
    buckets: dict[str, list[str]] = {
        "new_rule": [],
        "feature_interaction": [],
        "output_formatting": [],
        "validation_semantics": [],
        "config_defaults": [],
    }

    for py_file in sorted(pkg_dir.rglob("*.py")):
        rel = py_file.relative_to(pkg_dir)
        mod_name = ".".join(rel.with_suffix("").parts)
        modules.append(mod_name)

        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name.startswith("_"):
                    continue
                sig = _format_args(node.args)
                doc = (ast.get_docstring(node) or "").splitlines()[0] if ast.get_docstring(node) else ""
                sym = SymbolInfo(
                    module=mod_name,
                    kind="function",
                    name=node.name,
                    qualname=node.name,
                    signature=sig,
                    docstring=doc,
                    lineno=node.lineno,
                )
                symbols.append(sym)
                buckets[_bucket_symbol(mod_name, sym.qualname)].append(f"{mod_name}.{sym.qualname}")
            elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                doc = (ast.get_docstring(node) or "").splitlines()[0] if ast.get_docstring(node) else ""
                symbols.append(
                    SymbolInfo(
                        module=mod_name,
                        kind="class",
                        name=node.name,
                        qualname=node.name,
                        signature="()",
                        docstring=doc,
                        lineno=node.lineno,
                    )
                )
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not item.name.startswith("_"):
                        m_doc = (ast.get_docstring(item) or "").splitlines()[0] if ast.get_docstring(item) else ""
                        qual = f"{node.name}.{item.name}"
                        sym = SymbolInfo(
                            module=mod_name,
                            kind="method",
                            name=item.name,
                            qualname=qual,
                            signature=_format_args(item.args),
                            docstring=m_doc,
                            lineno=item.lineno,
                        )
                        symbols.append(sym)
                        buckets[_bucket_symbol(mod_name, qual)].append(f"{mod_name}.{qual}")

    repo_map = RepoMap(
        package_root=str(pkg_dir),
        modules=modules,
        symbols=symbols,
        extension_buckets=buckets,
    )
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(asdict(repo_map), indent=2) + "\n")
    return repo_map
