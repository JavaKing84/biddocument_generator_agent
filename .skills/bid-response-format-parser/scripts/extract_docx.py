#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract_docx.py —— 把 .docx 按文档流导出为结构化文本 / JSON。

用途：解析招标方的「投标文件响应格式」docx 时，先做无损结构化抽取，
再由模型判定章节类型、抽取槽位。不修改源文件，不依赖 Word。

依赖：python-docx（pip install python-docx）

用法：
    python extract_docx.py 输入.docx                  # 打印 Markdown 视图
    python extract_docx.py 输入.docx -o out.md        # 写 Markdown
    python extract_docx.py 输入.docx --json out.json  # 写结构化 JSON（推荐）
    python extract_docx.py 输入.docx --md out.md --json out.json

Markdown 视图标记约定：
    # 标题        <- 由大纲级别或 Heading 样式识别，行尾注释给出行内元信息
    [[图片]]       <- 该段落含内嵌图片（示例图/截图占位）
    [表格开始] ... [表格结束]

JSON 视图结构：
    {"file":..., "sha256":..., "meta":{...}, "blocks":[{"i":1,"kind":"p",...}, {"kind":"tbl","rows":[...]}]}
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

try:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
except ImportError:  # pragma: no cover
    sys.exit("缺少依赖：pip install python-docx")


def heading_level(par: Paragraph) -> int | None:
    """返回 1-6 的标题层级；非标题返回 None。"""
    style = (par.style.name or "") if par.style is not None else ""
    if style.lower().startswith("heading"):
        digits = "".join(ch for ch in style if ch.isdigit())
        if digits:
            return int(digits)
    ppr = par._p.pPr
    if ppr is not None and ppr.outlineLvl is not None:
        try:
            return int(ppr.outlineLvl.val) + 1
        except Exception:
            return None
    return None


def iter_blocks(doc: Document):
    for child in doc.element.body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            yield Paragraph(child, doc)
        elif tag == "tbl":
            yield Table(child, doc)


def paragraph_has_image(par: Paragraph) -> bool:
    xml = par._p.xml
    return "w:drawing" in xml or "v:imagedata" in xml


def clean_cell(text: str) -> str:
    text = " ".join(text.split())
    return text.replace("|", "\\|")


def table_rows(tbl: Table) -> tuple[list[list[str]], bool]:
    """返回 (行x列 文本, 是否存在横向合并的重复单元格)。"""
    rows: list[list[str]] = []
    merged = False
    for row in tbl.rows:
        cells = [clean_cell(c.text) for c in row.cells]
        # 横向合并会让同一文本在相邻单元格重复；保留首现，其余标记为空
        deduped: list[str] = []
        for idx, val in enumerate(cells):
            if idx and val and val == cells[idx - 1]:
                deduped.append("")
                merged = True
            else:
                deduped.append(val)
        rows.append(deduped)
    return rows, merged


def table_to_md(rows: list[list[str]]) -> str:
    if not rows:
        return "[空表格]"
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    for r in rows[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def section_info(doc: Document) -> list[dict]:
    out = []
    for i, s in enumerate(doc.sections):
        out.append(
            {
                "index": i,
                "page_cm": [round(s.page_width.cm, 2), round(s.page_height.cm, 2)],
                "orientation": "landscape" if s.page_width > s.page_height else "portrait",
                "margin_cm": {
                    "top": round(s.top_margin.cm, 2),
                    "bottom": round(s.bottom_margin.cm, 2),
                    "left": round(s.left_margin.cm, 2),
                    "right": round(s.right_margin.cm, 2),
                },
            }
        )
    return out


def header_footer_text(docx_path: Path) -> dict:
    """页眉页脚文本（很多模板把项目名放这里，漏读会丢失项目信息）。"""
    out: dict[str, str] = {}
    with zipfile.ZipFile(docx_path) as zf:
        for name in zf.namelist():
            if re.match(r"word/(header|footer)\d*\.xml$", name):
                xml = zf.read(name).decode("utf-8", "ignore")
                text = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", xml))
                if text.strip():
                    out[name] = text.strip()
    return out


def media_list(docx_path: Path) -> list[str]:
    with zipfile.ZipFile(docx_path) as zf:
        return [
            f"{n} ({zf.getinfo(n).file_size} B)"
            for n in zf.namelist()
            if n.startswith("word/media/")
        ]


def build(src: Path) -> tuple[list[str], dict]:
    doc = Document(str(src))
    md: list[str] = []
    blocks: list[dict] = []

    for i, block in enumerate(iter_blocks(doc), start=1):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            image = paragraph_has_image(block)
            if not text and not image:
                continue
            lvl = heading_level(block)
            style = block.style.name if block.style is not None else ""
            bold = any(r.bold for r in block.runs if r.text.strip())
            blocks.append(
                {
                    "i": i,
                    "kind": "p",
                    "text": text,
                    "style": style,
                    "outline": lvl,
                    "bold": bool(bold),
                    "image": image,
                }
            )
            if image and not text:
                md.append("[[图片]]")
                continue
            if lvl:
                md.append(f"\n{'#' * min(lvl, 6)} {text}   <!--H{lvl}|{style}-->")
            else:
                suffix = f"   <!--{'粗体' if bold else '正文'}|{style}-->"
                md.append(text + (suffix if bold else ""))
        else:
            rows, merged = table_rows(block)
            blocks.append(
                {
                    "i": i,
                    "kind": "tbl",
                    "rows": rows,
                    "cols": max((len(r) for r in rows), default=0),
                    "merged": merged,
                }
            )
            md.append("\n[表格开始]")
            md.append(table_to_md(rows))
            md.append("[表格结束]\n")

    meta = {
        "file": src.name,
        "sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
        "bytes": src.stat().st_size,
        "sections": section_info(doc),
        "tables": len(doc.tables),
        "images": media_list(src),
        "header_footer": header_footer_text(src),
        "paragraph_styles": sorted({p.style.name for p in doc.paragraphs if p.style}),
    }
    return md, {"meta": meta, "blocks": blocks}


def main() -> None:
    ap = argparse.ArgumentParser(description="导出 docx 结构与文本")
    ap.add_argument("input", help="输入 .docx")
    ap.add_argument("-o", "--md", help="Markdown 输出路径；缺省打印到 stdout")
    ap.add_argument("--json", dest="json_out", help="结构化 JSON 输出路径")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.is_file():
        sys.exit(f"找不到文件：{src}")

    md_lines, payload = build(src)
    header = [
        f"# 源文件：{payload['meta']['file']}",
        f"- sha256：{payload['meta']['sha256']}",
        f"- 表格 {payload['meta']['tables']} 张；图片 {len(payload['meta']['images'])} 张；"
        f"节 {len(payload['meta']['sections'])} 个",
        "",
    ]
    md_text = "\n".join(header + md_lines)

    if args.md:
        Path(args.md).write_text(md_text, encoding="utf-8")
        print(f"markdown -> {args.md} ({len(md_lines)} 行)")
    elif not args.json_out:
        print(md_text)

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(f"json -> {args.json_out} ({len(payload['blocks'])} 块)")


if __name__ == "__main__":
    main()
