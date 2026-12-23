#!/usr/bin/env python3
"""Check that local Markdown links resolve and table column counts stay consistent."""
from __future__ import annotations

import os
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", "venv", "backend/uploads"}
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\n]+)\)")


def markdown_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.endswith(".md"):
                yield Path(dirpath) / name


def strip_fenced_blocks(text: str) -> str:
    lines = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            lines.append("")
        else:
            lines.append("" if in_fence else line)
    return "\n".join(lines)


def check_links(path: Path, text: str):
    errors = []
    checked = 0
    for lineno, line in enumerate(text.splitlines(), 1):
        for match in LINK_RE.finditer(line):
            target = match.group(1).strip()
            if target.startswith("<"):
                target = target.strip("<>")
            target = target.split(" ")[0]
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target = urllib.parse.unquote(target.split("#")[0])
            if not target:
                continue
            checked += 1
            resolved = (path.parent / target).resolve()
            if not resolved.exists():
                errors.append(f"{path.relative_to(ROOT)}:{lineno}: broken link -> {target}")
    return checked, errors


def check_tables(path: Path, text: str):
    errors = []
    table = []
    start = 0

    def flush():
        if len(table) >= 2:
            counts = [re.sub(r"`[^`]*`", "CODE", row).strip().count("|") for _, row in table]
            if len(set(counts)) > 1:
                errors.append(f"{path.relative_to(ROOT)}:{start}: inconsistent table columns {counts}")

    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            if not table:
                start = lineno
            table.append((lineno, line))
        else:
            flush()
            table = []
    flush()
    return errors


def main() -> int:
    files = list(markdown_files())
    link_count = 0
    errors = []
    for path in files:
        text = strip_fenced_blocks(path.read_text(encoding="utf-8"))
        checked, link_errors = check_links(path, text)
        link_count += checked
        errors.extend(link_errors)
        errors.extend(check_tables(path, text))
    if errors:
        print("Documentation check failed:", file=sys.stderr)
        for error in errors:
            print("  " + error, file=sys.stderr)
        return 1
    print(f"Documentation check passed: {len(files)} Markdown files, {link_count} local links, tables ok.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
