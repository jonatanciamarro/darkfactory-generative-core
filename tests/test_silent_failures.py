"""IMP-0024: no silent failures in runtime paths.

Two AST-level contracts over ``src/``:

1. No ``except: pass`` handlers in runtime code. Exempt by design:
   - ``try`` statements outside any function (module import-time guards
     with stub fallbacks — the established pattern in this codebase,
     including the ADR-01 UTF-8 reconfigure guard nested in a top-level
     ``if``; the module ``logger`` typically does not exist yet there)
     and handlers whose ``try`` body is import-only;
   - control-flow handlers (``CancelledError`` / ``KeyboardInterrupt`` /
     ``EOFError``), where swallowing is the shutdown signal itself.
2. No bare ``subprocess.run(...)`` expression statements without an
   explicit ``check`` — the result must be assigned and verified by the
   caller, or the call must opt into ``check=True``.

RED phase (IMP-0024): both contracts fail on the pre-fix tree, listing
every offending site. GREEN: offenders replaced by logging / verified
return codes without changing the surrounding control flow.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import TypeGuard

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC = PROJECT_ROOT / "src"

_CONTROL_FLOW = {"CancelledError", "KeyboardInterrupt", "EOFError"}


def _python_files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def _handler_type_names(handler: ast.ExceptHandler) -> set[str]:
    names: set[str] = set()

    def collect(node: ast.AST | None) -> None:
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.Tuple):
            for elt in node.elts:
                collect(elt)

    collect(handler.type)
    return names


def _is_import_only_try(node: ast.Try) -> bool:
    return bool(node.body) and all(
        isinstance(stmt, (ast.Import, ast.ImportFrom)) for stmt in node.body
    )


def find_silent_except_pass() -> list[str]:
    offenders: list[str] = []
    def collect_runtime_tries(node: ast.AST, in_function: bool, out: list[ast.Try]) -> None:
        for child in ast.iter_child_nodes(node):
            now_inside = in_function or isinstance(
                child, (ast.FunctionDef, ast.AsyncFunctionDef)
            )
            if isinstance(child, ast.Try) and now_inside:
                out.append(child)
            collect_runtime_tries(child, now_inside, out)

    for path in _python_files():
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        runtime_tries: list[ast.Try] = []
        collect_runtime_tries(tree, False, runtime_tries)
        for node in runtime_tries:
            if _is_import_only_try(node):
                continue
            for handler in node.handlers:
                if len(handler.body) == 1 and isinstance(handler.body[0], ast.Pass):
                    if _handler_type_names(handler) & _CONTROL_FLOW:
                        continue
                    rel = path.relative_to(PROJECT_ROOT)
                    offenders.append(f"{rel}:{handler.lineno}")
    return offenders


def _is_subprocess_run_call(node: ast.AST) -> TypeGuard[ast.Call]:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "run"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "subprocess"
    )


def _has_explicit_check(call: ast.Call) -> bool:
    for kw in call.keywords:
        if kw.arg == "check":
            return isinstance(kw.value, ast.Constant) and kw.value.value is True
    return False


def find_bare_subprocess_runs() -> list[str]:
    offenders: list[str] = []
    for path in _python_files():
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Expr)
                and _is_subprocess_run_call(node.value)
                and not _has_explicit_check(node.value)
            ):
                rel = path.relative_to(PROJECT_ROOT)
                offenders.append(f"{rel}:{node.lineno}")
    return offenders


def test_no_silent_except_pass_in_runtime_paths() -> None:
    offenders = find_silent_except_pass()
    assert offenders == [], (
        "Silent `except: pass` in runtime paths (IMP-0024) — log instead:\n"
        + "\n".join(offenders)
    )


def test_no_bare_subprocess_run_without_check() -> None:
    offenders = find_bare_subprocess_runs()
    assert offenders == [], (
        "Bare subprocess.run(...) without check=True (IMP-0024) — assign and "
        "verify the result or opt into check=True:\n" + "\n".join(offenders)
    )
