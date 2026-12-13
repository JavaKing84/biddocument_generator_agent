#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_docx.py —— 最终 DOCX 回读校验（生成后必须执行）。

校验的是"交付文件本身"，不是中间 md：能否重开、章节标题数、表格数、页眉页脚、
页面设置、残留占位（【待补】/{{槽位}}）、疑似未更新目录域。

用法：
  python verify_docx.py --docx 商务标书.docx [--min-headings 3] [--report 校验.json]
退出码：0 通过（可有 warning）；1 失败。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from docx import Document
    from docx.shared import Cm
except ImportError:
    sys.exit("缺少依赖：pip install python-docx")


def cm(v) -> float | None:
    return round(v.cm, 2) if v is not None else None


def main() -> int:
    ap = argparse.ArgumentParser(description="DOCX 回读校验")
    ap.add_argument("--docx", required=True)
    ap.add_argument("--min-headings", type=int, default=1)
    ap.add_argument("--report", help="输出校验 JSON")
    args = ap.parse_args()

    path = Path(args.docx)
    errors: list[str] = []
    warnings: list[str] = []
    if not path.exists():
        print(f"文件不存在：{path}", file=sys.stderr)
        return 1

    try:
        doc = Document(str(path))
    except Exception as exc:
        print(f"无法打开 DOCX：{exc}", file=sys.stderr)
        return 1

    headings = [p.text.strip() for p in doc.paragraphs if p.style.name.startswith("Heading")]
    tables = len(doc.tables)
    texts = "\n".join(p.text for p in doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            texts += "\n" + " | ".join(c.text for c in row.cells)

    placeholders = sorted(set(re.findall(r"【待补：[^】]*】|【待招标文件确认】|\{\{[^{}]*\}\}", texts)))
    sections = doc.sections
    layout = []
    for s in sections:
        layout.append({
            "page_w_cm": cm(s.page_width), "page_h_cm": cm(s.page_height),
            "margin_left_cm": cm(s.left_margin), "margin_right_cm": cm(s.right_margin),
            "margin_top_cm": cm(s.top_margin), "margin_bottom_cm": cm(s.bottom_margin),
            "header": s.header.paragraphs[0].text if s.header.paragraphs else "",
            "footer_has_field": any("PAGE" in (r._r.xml or "") for p in s.footer.paragraphs for r in p.runs),
        })

    if len(headings) < args.min_headings:
        errors.append(f"标题数 {len(headings)} 少于 {args.min_headings}")
    if not sections:
        errors.append("没有页面节（section）")
    if not layout or not layout[0]["footer_has_field"]:
        warnings.append("页脚未检测到 PAGE 域（可能是模板差异）")
    if "目录" in texts and "更新域" in texts:
        warnings.append("目录域尚未更新：打开 Word 后需右键→更新域再定稿")

    result = {
        "file": str(path),
        "size_kb": round(path.stat().st_size / 1024, 1),
        "headings": len(headings),
        "heading_samples": headings[:8],
        "tables": tables,
        "sections": len(sections),
        "layout": layout,
        "placeholders": placeholders,
        "errors": errors,
        "warnings": warnings,
    }

    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{path.name}：{result['size_kb']} KB / 标题 {len(headings)} / 表格 {tables} / "
          f"节 {len(sections)} / 占位 {len(placeholders)}")
    for w in warnings:
        print(f"[warn] {w}")
    for e in errors:
        print(f"[error] {e}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
