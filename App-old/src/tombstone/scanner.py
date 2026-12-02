"""
Static AST Scanner and Dependency Gravedigger.
Parses AST, maps call graphs, detects unreferenced functions, reflection risks, and zombie dependencies.
"""

import ast
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set


@dataclass
class DeadNodeCandidate:
    name: str
    node_type: str  # "function", "class", "import", "dependency"
    file_path: str
    lineno: int
    end_lineno: int
    lines_count: int
    risk_level: str  # "SAFE", "ELEVATED_DYNAMIC", "ZOMBIE_DEP"
    description: str
    reason: str
    epitaph: str = ""


class ASTVisitor(ast.NodeVisitor):
    def __init__(self, filename: str):
        self.filename = filename
        self.definitions: Dict[str, ast.FunctionDef] = {}
        self.calls: Set[str] = set()
        self.imports: Dict[str, int] = {}
        self.name_lookups: Set[str] = set()
        self.has_reflection: bool = False

    def visit_FunctionDef(self, node: ast.FunctionDef):
        # Ignore dunder methods and test functions
        if not node.name.startswith("__") and not node.name.startswith("test_"):
            self.definitions[node.name] = node
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        if isinstance(node.func, ast.Name):
            self.calls.add(node.func.id)
            if node.func.id in ("getattr", "globals", "locals", "eval"):
                self.has_reflection = True
        elif isinstance(node.func, ast.Attribute):
            self.calls.add(node.func.attr)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name):
        self.name_lookups.add(node.id)
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            self.imports[alias.asname or alias.name] = node.lineno
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        for alias in node.names:
            self.imports[alias.asname or alias.name] = node.lineno
        self.generic_visit(node)


def scan_repository(target_path: str) -> List[DeadNodeCandidate]:
    """Scan the target repository for dead functions, ghost imports, and zombie dependencies."""
    root = Path(target_path).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Target path does not exist: {target_path}")

    all_definitions: Dict[str, tuple[str, ast.FunctionDef]] = {}
    all_calls: Set[str] = set()
    all_name_lookups: Set[str] = set()
    all_imports: Dict[str, list[tuple[str, int]]] = {}
    files_with_reflection: Set[str] = set()
    all_imported_module_roots: Set[str] = set()

    py_files = list(root.rglob("*.py")) if root.is_dir() else ([root] if root.suffix == ".py" else [])

    # 1. Parse AST across all files
    for py_file in py_files:
        try:
            content = py_file.read_text(encoding="utf-8")
            tree = ast.parse(content, filename=str(py_file))
            visitor = ASTVisitor(str(py_file))
            visitor.visit(tree)

            for name, node in visitor.definitions.items():
                all_definitions[name] = (str(py_file), node)

            all_calls.update(visitor.calls)
            all_name_lookups.update(visitor.name_lookups)

            for imp, line in visitor.imports.items():
                all_imports.setdefault(imp, []).append((str(py_file), line))
                all_imported_module_roots.add(imp.split(".")[0])

            if visitor.has_reflection:
                files_with_reflection.add(str(py_file))
        except Exception as e:
            # Skip unparseable files safely
            continue

    candidates: List[DeadNodeCandidate] = []

    # 2. Evaluate uncalled functions
    for name, (file_path, node) in all_definitions.items():
        # A function is considered candidate if never directly called
        if name not in all_calls:
            end_lineno = getattr(node, "end_lineno", node.lineno)
            lines_count = end_lineno - node.lineno + 1

            # Check dynamic reflection risk
            # Flag if the function is potentially targeted by dynamic reflection (e.g. string formatting, getattr, globals lookup)
            is_dynamic_risk = False
            for ref_file in files_with_reflection:
                content = Path(ref_file).read_text(encoding="utf-8")
                # Look for dynamic dispatch patterns matching this function (e.g. suffix _worker, prefix, or literal string name)
                if f'"{name}"' in content or f"'{name}'" in content:
                    is_dynamic_risk = True
                    break
                # Check dynamic worker/handler pattern matching
                if "_worker" in name and ("_worker" in content and "globals()" in content):
                    is_dynamic_risk = True
                    break
                if "handler_" in name and ("handler_" in content and "getattr" in content):
                    is_dynamic_risk = True
                    break

            risk = "ELEVATED_DYNAMIC" if is_dynamic_risk else "SAFE"
            reason = "Potentially invoked via dynamic reflection (globals/getattr)" if is_dynamic_risk else "Zero callers in project call-graph"

            candidates.append(DeadNodeCandidate(
                name=name,
                node_type="function",
                file_path=file_path,
                lineno=node.lineno,
                end_lineno=end_lineno,
                lines_count=lines_count,
                risk_level=risk,
                description=f"def {name}() in {Path(file_path).name}:{node.lineno}",
                reason=reason
            ))

    # 3. Check for zombie packages in requirements.txt if present
    req_path = root / "requirements.txt" if root.is_dir() else root.parent / "requirements.txt"
    if req_path.exists():
        try:
            req_lines = req_path.read_text(encoding="utf-8").splitlines()
            for line_idx, line in enumerate(req_lines, start=1):
                clean_line = line.strip()
                if not clean_line or clean_line.startswith("#"):
                    continue
                pkg_name = clean_line.split("==")[0].split(">=")[0].split("<=")[0].strip()
                norm_pkg = pkg_name.replace("-", "_").lower()
                # If the package is never imported in any file
                if norm_pkg not in all_imported_module_roots and norm_pkg != "pytest":
                    candidates.append(DeadNodeCandidate(
                        name=pkg_name,
                        node_type="dependency",
                        file_path=str(req_path),
                        lineno=line_idx,
                        end_lineno=line_idx,
                        lines_count=1,
                        risk_level="ZOMBIE_DEP",
                        description=f"Zombie package '{pkg_name}' in requirements.txt:{line_idx}",
                        reason="Installed in requirements.txt but never imported across repository"
                    ))
        except Exception:
            pass

    return candidates
