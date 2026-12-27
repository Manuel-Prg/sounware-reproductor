#!/usr/bin/env python3
"""Scan Python and Rust source directories for oversized files and complexity hotspots."""

from __future__ import annotations

import argparse
import ast
import sys
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TARGETS = ("src", "rust/soundwave_core/src")
SKIP_DIRS = {"__pycache__", ".git", ".venv", "target", "build", "dist", "build-appimage"}


@dataclass
class FileMetric:
    path: Path
    lines: int
    code_lines: int
    classes: int
    functions: int
    longest_symbol: str
    longest_symbol_lines: int


def _analyze_python(path: Path, text: str) -> tuple[int, int, str, int]:
    try:
        tree = ast.parse(text, filename=str(path))
    except SyntaxError:
        return 0, 0, "<syntax-error>", 0

    classes = 0
    functions = 0
    longest_name = "-"
    longest_span = 0

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            classes += 1
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions += 1
            end = getattr(node, "end_lineno", node.lineno)
            span = max(1, end - node.lineno + 1)
            if span > longest_span:
                longest_span = span
                longest_name = f"{node.name}()"

    return classes, functions, longest_name, longest_span


def _analyze_rust(text: str) -> tuple[int, int, str, int]:
    structs = 0
    fns = 0
    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped.startswith(("pub struct ", "struct ", "pub enum ", "enum ")):
            structs += 1
        elif "fn " in stripped and (
            stripped.startswith(("fn ", "pub fn ", "pub(crate) fn ", "async fn ", "pub async fn "))
        ):
            fns += 1
    return structs, fns, "-", 0


def scan_paths(roots: list[Path], min_lines: int) -> list[FileMetric]:
    metrics: list[FileMetric] = []
    files: list[Path] = []

    for root in roots:
        if root.is_file():
            files.append(root)
            continue
        if not root.exists():
            continue
        for p in root.rglob("*"):
            if any(part in SKIP_DIRS for part in p.parts):
                continue
            if p.is_file() and p.suffix in (".py", ".rs"):
                files.append(p)

    for file_path in sorted(set(files)):
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        all_lines = text.splitlines()
        total = len(all_lines)
        if total < min_lines:
            continue
        code_lines = sum(
            1
            for ln in all_lines
            if ln.strip() and not ln.strip().startswith(("#", "//"))
        )
        if file_path.suffix == ".py":
            cls_n, fn_n, longest_sym, longest_len = _analyze_python(file_path, text)
        else:
            cls_n, fn_n, longest_sym, longest_len = _analyze_rust(text)

        metrics.append(
            FileMetric(
                path=file_path,
                lines=total,
                code_lines=code_lines,
                classes=cls_n,
                functions=fn_n,
                longest_symbol=longest_sym,
                longest_symbol_lines=longest_len,
            )
        )

    metrics.sort(key=lambda m: m.lines, reverse=True)
    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Detect oversized modules and refactoring candidates."
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="Directories or files to scan (defaults to src/ and rust/soundwave_core/src/).",
    )
    parser.add_argument(
        "--min-lines",
        type=int,
        default=1,
        help="Only list files with at least this many lines (default: 1).",
    )
    parser.add_argument(
        "--max-lines",
        type=int,
        default=350,
        help="Line budget threshold used to flag hotspots (default: 350).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit with non-zero status if any scanned file exceeds --max-lines.",
    )
    args = parser.parse_args()

    target_paths = [Path(p) for p in (args.paths or DEFAULT_TARGETS)]
    results = scan_paths(target_paths, args.min_lines)

    if not results:
        print("No matching Python/Rust files found.")
        return 0

    print(
        f"{'STATUS':<8} {'LINES':>6} {'CODE':>6} {'CLS':>4} {'FNS':>4} "
        f"{'LONGEST_FN':<28} PATH"
    )
    print("-" * 96)

    violations = 0
    for m in results:
        over = m.lines > args.max_lines
        if over:
            violations += 1
        status = "HOTSPOT" if over else "OK"
        fn_info = (
            f"{m.longest_symbol} ({m.longest_symbol_lines}L)"
            if m.longest_symbol_lines
            else "-"
        )
        print(
            f"{status:<8} {m.lines:>6} {m.code_lines:>6} {m.classes:>4} {m.functions:>4} "
            f"{fn_info:<28} {m.path}"
        )

    print("-" * 96)
    print(
        f"Scanned {len(results)} file(s) | Budget: <= {args.max_lines} lines | "
        f"Hotspots: {violations}"
    )

    if args.check and violations > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
