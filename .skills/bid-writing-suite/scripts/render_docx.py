#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_docx.py —— 把 generate_bid.py 生成的逐章 .md 装配成一个 .docx。

依赖：python-docx（pip install python-docx）

用法：
  python render_docx.py --out <生成目录> [--title 投标文件]
  -> 在 <生成目录>/../投标文件_<项目>.docx 或 --title 指定名称
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.shared import Pt
except ImportError:
    sys.exit("缺少依赖：pip install python-docx")


def _is_table_row(line: str) -> bool:
    return line.strip().startswith("|") and line.strip().endswith("|")


def _is_sep_row(line: str) -> bool:
    return bool(re.fullmatch(r"\s*\|?(\s*:?-+:?\s*\|)+\s*", line.strip()))


def _cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def add_markdown_block(doc: Document, lines: list[str], start: int, end: int) -> None:
    """把 [start, end) 区间的行渲染进 docx（支持标题/段落/表格）。"""
    i = start
    while i < end:
        line = lines[i]
        s = line.rstrip()
        if not s.strip():
            i += 1
            continue
        if s.startswith("[表格开始]"):
            j = i + 1
            rows: list[list[str]] = []
            while j < end and lines[j].strip() != "[表格结束]":
                if _is_table_row(lines[j]) and not _is_sep_row(lines[j]):
                    rows.append(_cells(lines[j]))
                j += 1
            if rows:
                ncol = max(len(r) for r in rows)
                rows = [r + [""] * (ncol - len(r)) for r in rows]
                tbl = doc.add_table(rows=0, cols=ncol)
                tbl.style = "Table Grid"
                for r in rows:
                    cells = tbl.add_row().cells
                    for k, val in enumerate(r):
                        cells[k].text = val
            i = j + 1
            continue
        if s.startswith("### "):
            doc.add_heading(s[4:].strip(), level=3)
        elif s.startswith("## "):
            doc.add_heading(s[3:].strip(), level=2)
        elif s.startswith("# "):
            doc.add_heading(s[2:].strip(), level=1)
        elif s.startswith("> "):
            p = doc.add_paragraph(s[2:].strip())
            p.runs[0].italic = True
        elif s.startswith("- "):
            doc.add_paragraph(s[2:].strip(), style="List Bullet")
        else:
            doc.add_paragraph(s)
        i += 1


def main() -> None:
    ap = argparse.ArgumentParser(description="逐章 md 装配为 docx")
    ap.add_argument("--out", required=True, help="generate_bid.py 的输出目录")
    ap.add_argument("--title", help="文档标题（缺省用目录名）")
    ap.add_argument("--output", help="输出 docx 路径（缺省 <out>/../投标文件.docx）")
    args = ap.parse_args()

    out = Path(args.out)
    if not out.is_dir():
        sys.exit(f"找不到输出目录：{out}")

    md_files = sorted(
        f for f in out.glob("*.md")
        if not f.name.startswith("00_")
    )
    if not md_files:
        sys.exit("没有可装配的章节 .md（先运行 generate_bid.py）")

    doc = Document()
    # 默认字体：宋体（中文）+ 标题不加粗过度的默认样式即可
    title = args.title or out.name
    doc.add_heading(title, level=0)

    for f in md_files:
        lines = f.read_text(encoding="utf-8").splitlines()
        add_markdown_block(doc, lines, 0, len(lines))
        doc.add_page_break()

    dst = Path(args.output) if args.output else out.parent / f"{title}.docx"
    doc.save(str(dst))
    print(f"written: {dst}（{len(md_files)} 章）")


if __name__ == "__main__":
    main()
