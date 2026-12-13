#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract.py —— 多格式招标文件提取器。

把一份招标相关文件按类型导出为统一结构：
  - Markdown 视图（人读，供模型/人复核）
  - JSON 结构化块（程序读，供后续解析）

支持类型：
  .docx            python-docx（容错：无页边距节、关系指向 NULL 等畸形结构）
  .xlsx            openpyxl（每 sheet 一张表）
  .pdf             优先文本层（pypdf，可选依赖）；无文本层 -> OCR
  .png/.jpg/...    OCR（PaddleOCR，可选依赖）

用法：
  python extract.py <文件> [--md out.md] [--json out.json] [--ocr]

依赖策略：python-docx / openpyxl 必装；pypdf、paddleocr 可选，缺省时优雅降级并提示。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import zipfile
from pathlib import Path

try:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    HAS_DOCX = True
except ImportError:  # pragma: no cover
    HAS_DOCX = False

try:
    import openpyxl
    HAS_XLSX = True
except ImportError:  # pragma: no cover
    HAS_XLSX = False


# ---------------------------------------------------------------------------
# docx 容错
# ---------------------------------------------------------------------------
def _cm(v) -> str:
    try:
        return f"{round(v.cm, 2)}cm" if v is not None else "?"
    except Exception:
        return "?"


def _iter_blocks(doc):
    for child in doc.element.body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            yield Paragraph(child, doc)
        elif tag == "tbl":
            yield Table(child, doc)


def _heading_level(par):
    style = (par.style.name or "") if par.style is not None else ""
    if style.lower().startswith("heading"):
        d = "".join(ch for ch in style if ch.isdigit())
        if d:
            return int(d)
    ppr = par._p.pPr
    if ppr is not None and ppr.outlineLvl is not None:
        try:
            return int(ppr.outlineLvl.val) + 1
        except Exception:
            return None
    return None


def _clean(s):
    return " ".join(s.split()).replace("|", "\\|")


def _table_rows(tbl):
    rows = []
    for row in tbl.rows:
        cells = [_clean(c.text) for c in row.cells]
        dedup = []
        for idx, v in enumerate(cells):
            dedup.append("" if (idx and v and v == cells[idx - 1]) else v)
        rows.append(dedup)
    return rows


def _fix_null_rels(src: Path) -> Path:
    """把关系里 Target 为 NULL 的条目剔除，写到一个临时副本，供 python-docx 打开。"""
    tmp = Path(tempfile.gettempdir()) / f"_fixed_{src.stem}.docx"
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(tmp, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".rels"):
                try:
                    text = data.decode("utf-8")
                except Exception:
                    text = data.decode("utf-8", "ignore")
                # 去掉 Target 指向 NULL（含 ../NULL 等）或空 Target 的 Relationship
                new = re.sub(
                    r'<Relationship\s+[^>]*\sTarget="[^"]*NULL[^"]*"[^>]*/>',
                    "", text, flags=re.IGNORECASE,
                )
                new = re.sub(
                    r'<Relationship\s+[^>]*\sTarget="\s*"[^>]*/>',
                    "", new,
                )
                data = new.encode("utf-8")
            zout.writestr(item, data)
    return tmp


def _open_docx(src: Path):
    try:
        return Document(str(src))
    except Exception as e:
        if "NULL" in str(e) or "no item named" in str(e):
            return Document(str(_fix_null_rels(src)))
        raise


def extract_docx(src: Path) -> dict:
    if not HAS_DOCX:
        return {"file": src.name, "error": "缺少 python-docx"}
    doc = _open_docx(src)
    blocks = []
    for i, block in enumerate(_iter_blocks(doc), 1):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if not text:
                continue
            lvl = _heading_level(block)
            bold = any(r.bold for r in block.runs if r.text.strip())
            blocks.append({"i": i, "kind": "p", "text": text, "level": lvl, "bold": bool(bold)})
        else:
            rows = _table_rows(block)
            blocks.append({"i": i, "kind": "tbl", "rows": rows,
                           "cols": max((len(r) for r in rows), default=0)})
    meta = {
        "sections": [
            {"page_w": _cm(s.page_width), "page_h": _cm(s.page_height),
             "top": _cm(s.top_margin), "bottom": _cm(s.bottom_margin),
             "left": _cm(s.left_margin), "right": _cm(s.right_margin)}
            for s in doc.sections
        ],
        "tables": len(doc.tables),
    }
    return {"file": src.name, "kind": "docx", "sha256": _sha(src),
            "meta": meta, "blocks": blocks}


def extract_xlsx(src: Path) -> dict:
    if not HAS_XLSX:
        return {"file": src.name, "error": "缺少 openpyxl"}
    wb = openpyxl.load_workbook(src, data_only=True, read_only=True)
    sheets = []
    for ws in wb.worksheets:
        rows = [[("" if c is None else str(c)) for c in row] for row in ws.iter_rows(values_only=True)]
        # 去掉全空行
        rows = [r for r in rows if any(x.strip() for x in r)]
        sheets.append({"name": ws.title, "rows": rows})
    return {"file": src.name, "kind": "xlsx", "sha256": _sha(src), "sheets": sheets}


def extract_pdf(src: Path, use_ocr: bool = False) -> dict:
    """优先文本层；无文本层或 --ocr 时走 OCR。"""
    text_pages = None
    try:
        from pypdf import PdfReader  # 可选依赖
        reader = PdfReader(str(src))
        text_pages = [p.extract_text() or "" for p in reader.pages]
    except ImportError:
        pass
    except Exception as e:
        text_pages = None
        sys.stderr.write(f"[warn] pypdf 解析失败：{e}\n")

    if text_pages is not None and any(t.strip() for t in text_pages) and not use_ocr:
        return {"file": src.name, "kind": "pdf-text", "sha256": _sha(src),
                "pages": [{"i": i + 1, "text": t} for i, t in enumerate(text_pages)]}
    # OCR 路径
    try:
        pages = _ocr_pdf(src)
        return {"file": src.name, "kind": "pdf-ocr", "sha256": _sha(src),
                "pages": [{"i": i + 1, "text": t} for i, t in enumerate(pages)]}
    except Exception as e:
        return {"file": src.name, "kind": "pdf", "sha256": _sha(src),
                "error": f"无文本层且 OCR 不可用：{e}", "needs_ocr": True}


def _patch_numpy_compat():
    """imgaug 0.4.0 依赖已移除的 numpy 别名（np.long/np.uintc 等），numpy>=1.24 下补回。"""
    import numpy as np
    aliases = {
        "bool": "bool_", "int": "int_", "float": "float64", "complex": "complex128",
        "object": "object_", "str": "str_", "unicode": "str_",
        "long": "int64", "uintc": "uint32", "ulong": "uint64",
        "longlong": "int64", "ulonglong": "uint64",
    }
    for alias, real in aliases.items():
        if not hasattr(np, alias):
            setattr(np, alias, getattr(np, real))


def _make_ocr():
    _patch_numpy_compat()
    from paddleocr import PaddleOCR  # 可选依赖
    # PaddleOCR 3.x 移除了 use_angle_cls/show_log；lang 两版通用
    return PaddleOCR(lang="ch")


def _ocr_result_text(res) -> str:
    """兼容 PaddleOCR 2.x/3.x 的识别结果 -> 文本。"""
    texts: list[str] = []
    if isinstance(res, str):
        return res
    # 3.x: predict() 返回 OCRResult 列表（.json / dict / 属性访问）
    for r in res or []:
        d = r
        if hasattr(r, "json") and isinstance(getattr(r, "json", None), dict):
            d = r.json
        if isinstance(d, dict):
            rec = d.get("rec_texts")
            if not rec:
                rec = (d.get("res") or {}).get("rec_texts")
            if rec:
                texts.extend(str(t) for t in rec)
        elif hasattr(d, "rec_texts"):
            texts.extend(str(t) for t in d.rec_texts)
    if texts:
        return "\n".join(texts)
    # 2.x: ocr() 返回 [[ [box,(text,score)], ... ], ...]
    for line in res or []:
        for item in line or []:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                second = item[1]
                texts.append(str(second[0]) if isinstance(second, (list, tuple)) else str(second))
    return "\n".join(t for t in texts if t)


def _run_ocr(ocr, img) -> str:
    if hasattr(ocr, "predict"):  # 3.x 优先
        return _ocr_result_text(ocr.predict(img))
    return _ocr_result_text(ocr.ocr(img, cls=True))  # 2.x


def _ocr_pdf(src: Path) -> list[str]:
    try:
        import pymupdf as fitz  # 渲染扫描 PDF 页
    except ImportError:
        import fitz
    ocr = _make_ocr()
    out = []
    with fitz.open(str(src)) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            import numpy as np
            from PIL import Image
            img = np.array(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
            out.append(_run_ocr(ocr, img))
    return out


def extract_image(src: Path) -> dict:
    ocr = _make_ocr()
    text = _run_ocr(ocr, str(src))
    return {"file": src.name, "kind": "image-ocr", "sha256": _sha(src), "text": text}


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# 统一 Markdown 输出
# ---------------------------------------------------------------------------
def to_markdown(payload: dict) -> str:
    lines = [f"# 文件：{payload.get('file')}", ""]
    if payload.get("error"):
        lines.append(f"[错误] {payload['error']}")
        if payload.get("needs_ocr"):
            lines.append("[提示] 该文件无文本层，需 OCR（--ocr 或先安装 PaddleOCR）")
        return "\n".join(lines)
    kind = payload.get("kind")
    if kind == "docx":
        for b in payload["blocks"]:
            if b["kind"] == "p":
                t = b["text"]
                if b.get("level"):
                    lines.append(f"\n{'#' * min(b['level'], 6)} {t}")
                else:
                    lines.append(t + (" **[粗]**" if b.get("bold") and len(t) < 50 else ""))
            else:
                lines.append("\n[表格开始]")
                rows = b["rows"]
                w = max(len(r) for r in rows)
                rows = [r + [""] * (w - len(r)) for r in rows]
                lines.append("| " + " | ".join(rows[0]) + " |")
                lines.append("|" + "---|" * w)
                for r in rows[1:]:
                    lines.append("| " + " | ".join(r) + " |")
                lines.append("[表格结束]\n")
    elif kind == "xlsx":
        for s in payload["sheets"]:
            lines.append(f"\n## 工作表：{s['name']}")
            lines.append("[表格开始]")
            w = max((len(r) for r in s["rows"]), default=0)
            for r in s["rows"]:
                r = r + [""] * (w - len(r))
                lines.append("| " + " | ".join(r) + " |")
            lines.append("[表格结束]")
    elif kind in ("pdf-text", "pdf-ocr"):
        for p in payload["pages"]:
            lines.append(f"\n## 第 {p['i']} 页")
            lines.append(p["text"])
    elif kind == "image-ocr":
        lines.append(payload["text"])
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="多格式招标文件提取")
    ap.add_argument("file", help="输入文件")
    ap.add_argument("--md", help="Markdown 输出路径")
    ap.add_argument("--json", help="JSON 输出路径")
    ap.add_argument("--ocr", action="store_true", help="PDF 强制走 OCR")
    args = ap.parse_args()

    src = Path(args.file)
    if not src.is_file():
        sys.exit(f"找不到文件：{src}")
    ext = src.suffix.lower()
    if ext == ".docx":
        payload = extract_docx(src)
    elif ext in (".xlsx", ".xlsm"):
        payload = extract_xlsx(src)
    elif ext == ".pdf":
        payload = extract_pdf(src, use_ocr=args.ocr)
    elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"):
        payload = extract_image(src)
    else:
        payload = {"file": src.name, "error": f"不支持的类型：{ext}"}

    md = to_markdown(payload)
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
        print(f"markdown -> {args.md}")
    elif not args.json:
        print(md)
    if args.json:
        Path(args.json).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"json -> {args.json}")


if __name__ == "__main__":
    main()
