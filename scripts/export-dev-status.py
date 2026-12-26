#!/usr/bin/env python3
"""Export VS Code-friendly mirrors (Markdown + CSV) from product/development-status.xlsx.

The xlsx workbook remains the editable master. Run this script after editing it:
    python3 scripts/export-dev-status.py
Requires openpyxl (pip install openpyxl).
"""
from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError as exc:  # pragma: no cover
    raise SystemExit("缺少 openpyxl，请先执行: python3 -m pip install openpyxl") from exc

ROOT = Path(__file__).resolve().parents[1]
XLSX = ROOT / "product" / "development-status.xlsx"
MD_PATH = ROOT / "product" / "development-status.md"
CSV_PATH = ROOT / "product" / "development-status.csv"

STATUS_DISPLAY = {
    "已实现": "✅ 已实现",
    "部分实现": "🟦 部分实现",
    "接口骨架": "🟨 接口骨架",
    "开发中": "🟧 开发中",
    "待开发": "⬜ 待开发",
    "待确认": "🟥 待确认",
}


def md(value: object) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\r", "").replace("\n", "<br>").strip()


def main() -> int:
    if not XLSX.exists():
        raise SystemExit(f"未找到台账主表: {XLSX}")
    wb = load_workbook(XLSX, data_only=False)
    ws = wb["功能清单"]
    headers = [ws.cell(row=3, column=c).value for c in range(1, 19)]
    features = []
    for r in range(4, ws.max_row + 1):
        values = [ws.cell(row=r, column=c).value for c in range(1, 19)]
        if not values[0]:
            continue
        features.append(values)

    # CSV mirror (UTF-8 BOM for Excel compatibility)
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(headers)
        writer.writerows(features)

    # Dictionary entries: status definitions, modules
    d = wb["字典"]
    statuses = [(d.cell(row=r, column=1).value, d.cell(row=r, column=2).value) for r in range(6, 12)]
    modules = [
        (d.cell(row=r, column=11).value, d.cell(row=r, column=12).value, d.cell(row=r, column=13).value)
        for r in range(6, 14)
    ]
    ov = wb["模块总览"]
    module_meta = {}
    for r in range(5, 13):
        code = ov.cell(row=r, column=1).value
        module_meta[code] = {
            "slug": ov.cell(row=r, column=2).value,
            "cn": ov.cell(row=r, column=3).value,
            "backend": ov.cell(row=r, column=4).value,
            "api": ov.cell(row=r, column=5).value,
            "service": ov.cell(row=r, column=6).value,
            "doc": ov.cell(row=r, column=7).value,
            "note": ov.cell(row=r, column=16).value,
        }
    change_ws = wb["变更记录"]
    version = change_ws.cell(row=5, column=1).value or "v1.1"
    baseline = change_ws.cell(row=5, column=2).value or ""
    by_module: dict[str, list[list[object]]] = defaultdict(list)
    for row in features:
        by_module[str(row[1])].append(row)
    statuses_counter = Counter(str(row[5]) for row in features)

    lines: list[str] = []
    lines.append("# 观微元 DeltaScope · 开发状态总表（VS Code 可读镜像）")
    lines.append("")
    lines.append(f"> 数据版本：**{version}**（{baseline}），共 **{len(features)}** 项功能 / {len(modules)} 个产品模块  ")
    lines.append("> 本文件由 `scripts/export-dev-status.py` 从 [development-status.xlsx](development-status.xlsx) 自动导出，供 VS Code 原生 Markdown 预览、全文搜索与审阅；**维护主表是 xlsx**。  ")
    lines.append("> 纯数据表（可用 Excel / VS Code CSV 插件打开）：[development-status.csv](development-status.csv)。  ")
    lines.append("> VS Code 原生不解析 xlsx；直接点开 xlsx 会看到二进制提示，不是文件损坏。Excel/WPS 或安装推荐扩展（见 `.vscode/extensions.json`）可正常打开；查看说明见 [README.md](README.md)。")
    lines.append("")
    lines.append("## 状态分布")
    lines.append("")
    lines.append("| 开发状态 | 数量 | 占比 |")
    lines.append("|---|---:|---:|")
    for name in ["已实现", "部分实现", "接口骨架", "开发中", "待开发", "待确认"]:
        count = statuses_counter.get(name, 0)
        lines.append(f"| {STATUS_DISPLAY[name]} | {count} | {count / len(features):.0%} |")
    lines.append(f"| **合计** | **{len(features)}** | **100%** |")
    lines.append("")
    lines.append("### 状态定义")
    lines.append("")
    lines.append("| 状态 | 含义 |")
    lines.append("|---|---|")
    for name, meaning in statuses:
        lines.append(f"| {STATUS_DISPLAY.get(str(name), md(name))} | {md(meaning)} |")
    lines.append("")
    lines.append("## 模块总览")
    lines.append("")
    lines.append("| 模块代码 | 产品模块 | 中文名称 | 功能总数 | 已实现 | 部分实现 | 接口骨架 | 开发中 | 待开发 | 待确认 | 已实现占比 | 当前阶段/近期重点 |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    totals: Counter[str] = Counter()
    for code, slug, cn in modules:
        rows = by_module.get(str(slug), [])
        cnt = Counter(str(row[5]) for row in rows)
        for key in ["已实现", "部分实现", "接口骨架", "开发中", "待开发", "待确认"]:
            totals[key] += cnt.get(key, 0)
        totals["all"] += len(rows)
        meta = module_meta.get(str(code), {})
        pct = f"{cnt.get('已实现', 0) / len(rows):.0%}" if rows else "0%"
        lines.append(
            f"| {md(code)} | `{md(slug)}` | {md(cn)} | {len(rows)} | {cnt.get('已实现', 0)} | {cnt.get('部分实现', 0)} | "
            f"{cnt.get('接口骨架', 0)} | {cnt.get('开发中', 0)} | {cnt.get('待开发', 0)} | {cnt.get('待确认', 0)} | {pct} | {md(meta.get('note'))} |"
        )
    tpct = f"{totals.get('已实现', 0) / totals['all']:.0%}" if totals["all"] else "0%"
    lines.append(
        f"| **合计** | — | — | **{totals['all']}** | **{totals.get('已实现', 0)}** | **{totals.get('部分实现', 0)}** | "
        f"**{totals.get('接口骨架', 0)}** | **{totals.get('开发中', 0)}** | **{totals.get('待开发', 0)}** | **{totals.get('待确认', 0)}** | **{tpct}** | — |"
    )
    lines.append("")
    lines.append("## 功能清单（按产品模块）")
    lines.append("")
    lines.append("> 完整字段（功能说明、接口/入口、对应代码、验收编号、负责人、目标版本等）见 xlsx 或 csv；下表为便于预览的精简视图。")
    lines.append("")
    for code, slug, cn in modules:
        rows = by_module.get(str(slug), [])
        cnt = Counter(str(row[5]) for row in rows)
        meta = module_meta.get(str(code), {})
        summary = " / ".join(f"{k} {cnt.get(k, 0)}" for k in ["已实现", "部分实现", "接口骨架", "待开发", "待确认"] if cnt.get(k, 0))
        lines.append(f"### {md(code)} · {md(cn)}（`{md(slug)}`）")
        lines.append("")
        lines.append(f"- 代码：`{md(meta.get('backend'))}` ｜ API：`{md(meta.get('api'))}` ｜ 前端：`{md(meta.get('service'))}`")
        lines.append(f"- 产品文档：`{md(meta.get('doc'))}` ｜ 共 {len(rows)} 项：{summary}")
        lines.append("")
        lines.append("| ID | 功能分组 | 功能名称 | 开发状态 | 后端/前端 | 阶段 | 优先级 | 依赖/待确认 | 功能说明与备注 |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for row in rows:
            fid, mod, group, name, desc, dev, be, fe, api, code_path, ac, phase, pri, deps, owner, version_t, note, updated = row
            desc_note = str(desc or "")
            if note:
                desc_note += "；备注：" + str(note)
            lines.append(
                f"| {md(fid)} | {md(group)} | {md(name)} | {STATUS_DISPLAY.get(str(dev), md(dev))} | {md(be)} / {md(fe)} | "
                f"{md(phase)} | {md(pri)} | {md(deps)} | {md(desc_note)} |"
            )
        lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 维护说明")
    lines.append("")
    lines.append("- **主表**：在 Excel/WPS 中编辑 [development-status.xlsx](development-status.xlsx)（状态下拉、条件格式、表格自动扩展、模块总览公式自动汇总）。")
    lines.append("- **刷新镜像**：保存 xlsx 后，在仓库根目录执行 `python3 scripts/export-dev-status.py`（需 `pip install openpyxl`），重新生成本 Markdown 与 `development-status.csv`。")
    lines.append("- **VS Code 查看**：直接打开本 Markdown 并切换预览（`Cmd/Ctrl+Shift+V`）；或打开 CSV；或安装 `.vscode/extensions.json` 推荐的 **Excel Viewer** 扩展后预览 xlsx。")
    lines.append("- **规范**：状态/阶段/优先级/模块枚举的扩展方法见 xlsx “使用说明”与“字典”工作表；新增功能请同时在 [功能清单] 追加行并更新“最近更新”。")
    lines.append("")
    MD_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Exported {MD_PATH.relative_to(ROOT)} ({len(features)} features) and {CSV_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
