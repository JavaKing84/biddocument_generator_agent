# -*- coding: utf-8 -*-
"""按文档顺序把 .docx 的段落 / 表格 / 图片导出为结构化文本，便于人工与模型阅读。

用法：
    python tools/extract_docx.py <input.docx> <output.txt|output.md>
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


def iter_blocks(doc: Document):
    body = doc.element.body
    for child in body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            yield Paragraph(child, doc)
        elif tag == "tbl":
            yield Table(child, doc)


def heading_level(par: Paragraph) -> int | None:
    style = (par.style.name or "") if par.style is not None else ""
    if style.lower().startswith("heading"):
        digits = "".join(ch for ch in style if ch.isdigit())
        if digits:
            return int(digits)
    # 中文模板常直接用「标题 1」样式名或大纲级别
    ppr = par._p.pPr
    if ppr is not None and ppr.outlineLvl is not None:
        try:
            return int(ppr.outlineLvl.val) + 1
        except Exception:
            return None
    return None


def table_to_md(tbl: Table) -> str:
    rows = []
    for row in tbl.rows:
        cells = []
        for cell in row.cells:
            text = " ".join(cell.text.split())
            cells.append(text.replace("|", "\\|"))
        rows.append(cells)
    if not rows:
        return "[空表格]"
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    for r in rows[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def describe_images(docx_path: Path) -> list[str]:
    out = []
    with zipfile.ZipFile(docx_path) as zf:
        for name in zf.namelist():
            if name.startswith("word/media/"):
                out.append(f"{name} ({zf.getinfo(name).file_size} B)")
    return out


def main() -> None:
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    doc = Document(str(src))
    lines: list[str] = []
    idx = 0
    for block in iter_blocks(doc):
        idx += 1
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if not text:
                continue
            lvl = heading_level(block)
            prefix = "#" * min(lvl + 0, 6) + " " if lvl else ""
            style = block.style.name if block.style is not None else ""
            if lvl:
                lines.append(f"\n{prefix}{text}   <!--H{lvl}|{style}-->")
            else:
                runs_bold = any(r.bold for r in block.runs if r.text.strip())
                mark = "**粗体**" if runs_bold and len(text) < 40 else ""
                lines.append(f"{text}{('   <!--' + mark + '|' + style + '-->') if mark else ''}")
        else:
            lines.append("\n[表格开始]")
            lines.append(table_to_md(block))
            lines.append("[表格结束]\n")

    images = describe_images(src)
    header = [
        f"# 源文件：{src.name}",
        f"- 段落/表格块数：{idx}",
        f"- 文档内嵌图片：{len(images)}",
        "",
    ]
    lines = header + lines + ["\n## 内嵌图片清单"] + [f"- {i}" for i in images]

    # 章节列表统计
    headings = [ln for ln in lines if "<!--H" in ln]
    lines += ["\n## 标题清单（后续分析用）"] + [f"{i+1}. {h}" for i, h in enumerate(headings)]

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("\n".join(lines), encoding="utf-8")
    print(f"written: {dst} ({len(lines)} lines, {len(headings)} headings)")


if __name__ == "__main__":
    main()
