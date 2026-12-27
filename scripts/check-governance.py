#!/usr/bin/env python3
"""Governance / P0 privacy guard used locally and in CI."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "docs/collaboration.md",
    "docs/project-plan.md",
    "docs/quality-gates.md",
    "docs/release-and-operations.md",
    "docs/project-metrics.md",
    "docs/architecture.md",
    "docs/api-contract.md",
    "SECURITY.md",
    "LICENSE",
    ".github/CODEOWNERS",
    ".github/pull_request_template.md",
    ".github/dependabot.yml",
    ".github/workflows/ci.yml",
    ".github/workflows/codeql.yml",
    ".github/ISSUE_TEMPLATE/feature.yml",
    ".github/ISSUE_TEMPLATE/bug.yml",
    ".github/ISSUE_TEMPLATE/decision.yml",
    "scripts/check-docs.py",
]

# Files tracked in git are public. Keep personal / team-identifying originals local-only.
FORBIDDEN_TRACKED_PREFIXES = (
    "product/reference/private/",
    "product/reference/presentation/pages/",
    "node_modules/",
    "backend/uploads/",
    "backend/.venv/",
)
FORBIDDEN_TRACKED_FILES = {
    "backend/.env",
    ".env",
    "product/reference/recommendation-form.docx",
    "product/reference/yiban-registration-form.docx",
    "product/reference/presentation/deltascope-mvp-presentation.pptx",
    "product/reference/presentation/deltascope-mvp-presentation.pptd",
}
FORBIDDEN_TRACKED_SUFFIXES = (".pyc", ".pyo", ".log", ".swp")


def git_lines(*args: str) -> list[str]:
    try:
        out = subprocess.run(
            ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [line.strip() for line in out.splitlines() if line.strip()]


def main() -> int:
    errors: list[str] = []
    for rel in REQUIRED_FILES:
        if not (ROOT / rel).is_file():
            errors.append(f"missing governance file: {rel}")

    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8") if (ROOT / ".gitignore").exists() else ""
    if "product/reference/private/" not in gitignore:
        errors.append(".gitignore must ignore product/reference/private/")
    if re.search(r"^backend/\.env$", gitignore, flags=re.M) is None:
        errors.append(".gitignore must ignore backend/.env")

    tracked = git_lines("ls-files")
    offensive = []
    for path in tracked:
        if (
            path in FORBIDDEN_TRACKED_FILES
            or path.startswith(FORBIDDEN_TRACKED_PREFIXES)
            or path.endswith(FORBIDDEN_TRACKED_SUFFIXES)
        ):
            offensive.append(path)
    if offensive:
        errors.append("sensitive/runtime files must not be tracked: " + ", ".join(sorted(offensive)))

    ci_path = ROOT / ".github/workflows/ci.yml"
    if ci_path.is_file():
        ci = ci_path.read_text(encoding="utf-8")
        for needle in ("--cov-fail-under=59", "test:frontend:coverage", "check:governance"):
            if needle not in ci:
                errors.append(f"CI missing quality/governance gate: {needle}")

    internal = [p for p in tracked if p.startswith("docs/") and p.endswith(".md")]
    print(f"Governance check: {len(REQUIRED_FILES)} required files, {len(tracked)} tracked files, {len(internal)} docs; PII/runtime guard active.")
    if errors:
        print("Governance check FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("Governance check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
