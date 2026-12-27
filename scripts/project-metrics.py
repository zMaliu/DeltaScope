#!/usr/bin/env python3
"""Collect lightweight, objective project metrics (git/files/Excel/optional tools) and write a snapshot."""
from __future__ import annotations

import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "docs" / "project-metrics-snapshot.md"


def run(*args: str) -> str:
    try:
        return subprocess.run(
            list(args), cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def main() -> int:
    try:
        import openpyxl  # type: ignore[import-not-found]
    except Exception:
        openpyxl = None

    commit_count = run("git", "rev-list", "--count", "HEAD") or "未采集"
    head = run("git", "rev-parse", "--short", "HEAD") or "未采集"
    authors = [line for line in run("git", "log", "--format=%an <%ae>").splitlines() if line]
    first_date = run("git", "log", "--reverse", "--format=%ad", "--date=short").splitlines()
    latest_date = run("git", "log", "-1", "--format=%ad", "--date=short") or "未采集"
    tags = run("git", "tag", "-l").splitlines()
    branches = run("git", "branch", "-a", "--format=%(refname:short)").splitlines()
    tracked = [line for line in run("git", "ls-files").splitlines() if line]
    docs_md = [p for p in tracked if p.startswith("docs/") and p.endswith(".md")]
    backend_tests = [p for p in tracked if p.startswith("backend/tests/test_") and p.endswith(".py")]
    frontend_tests = [p for p in tracked if p.startswith("frontend/tests/") and p.endswith(".test.js")]
    tracked_migrations = [p for p in tracked if p.startswith("backend/migrations/versions/") and p.endswith(".py")]
    migrations = sorted(Path(p).name for p in tracked_migrations)

    xlsx_line = "未采集（需要 openpyxl）"
    if openpyxl is not None and (ROOT / "product/development-status.xlsx").exists():
        wb = openpyxl.load_workbook(ROOT / "product/development-status.xlsx", read_only=True, data_only=True)
        ws = wb["功能清单"]
        rows = [r for r in ws.iter_rows(min_row=4, values_only=True) if r and r[0] and str(r[0]).strip()]
        counts = Counter(str(r[5] or "未知") for r in rows)
        xlsx_line = f"{len(rows)} 项功能（" + "、".join(f"{k} {v}" for k, v in counts.most_common()) + "）"

    lines = [
        "# 项目度量快照（自动生成）",
        "",
        f"> 采集时间：{date.today().isoformat()}；数据来源：Git 工作区 + 跟踪文件 + Excel 台账。重新生成：`python3 scripts/project-metrics.py`。",
        "",
        "| 指标 | 当前值 |",
        "|---|---|",
        f"| 当前 HEAD | `{head}` |",
        f"| 提交总数 | {commit_count} |",
        f"| 提交作者数（姓名+邮箱去重） | {len(set(authors))} |",
        f"| 首次/最近提交日期 | {first_date[0] if first_date else '未采集'} / {latest_date} |",
        f"| 本地分支数 | {len(branches)} |",
        f"| Git tag 数 | {len(tags)}" + (f"（{', '.join(tags[-5:])}）" if tags else "") + " |",
        f"| 跟踪文件总数 | {len(tracked)} |",
        f"| docs Markdown 文档数 | {len(docs_md)} |",
        f"| 后端测试文件数 | {len(backend_tests)} |",
        f"| 前端测试文件数 | {len(frontend_tests)} |",
        f"| 数据库迁移文件数 | {len(migrations)}（最新 {Path(migrations[-1]).stem if migrations else '无'}） |",
        f"| 开发状态台账 | {xlsx_line} |",
        "",
        "> 说明：CI 质量结果（测试通过数、覆盖率、Dependabot/CodeQL 告警）以 GitHub Actions / Security 页面实时结果为准；本快照只记录可离线复现的仓库事实，不替代 CI。",
        "",
    ]
    text = "\n".join(lines)
    SNAPSHOT.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())