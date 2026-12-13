"""从实际 PDF 反查标题页码，生成静态目录与响应索引，不依赖 Office 域更新。"""

import argparse
import json
import re
import sys
from pathlib import Path

import fitz
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


def compact(text):
    return re.sub(r"\s+", "", text or "")


def set_font(run, size=10.5):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    props = run._element.get_or_add_rPr()
    fonts = props.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        props.insert(0, fonts)
    fonts.set(qn("w:ascii"), "Times New Roman")
    fonts.set(qn("w:hAnsi"), "Times New Roman")
    fonts.set(qn("w:eastAsia"), "宋体")


def clear_paragraph(paragraph):
    for child in list(paragraph._p):
        if child.tag not in {qn("w:pPr"), qn("w:bookmarkStart"), qn("w:bookmarkEnd")}:
            paragraph._p.remove(child)


def format_toc_paragraph(paragraph, level):
    fmt = paragraph.paragraph_format
    fmt.left_indent = Cm(0.74 * level)
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(3)
    fmt.line_spacing = 1.0
    ppr = paragraph._p.get_or_add_pPr()
    tabs = ppr.find(qn("w:tabs"))
    if tabs is None:
        tabs = OxmlElement("w:tabs")
        ppr.append(tabs)
    for old in list(tabs):
        tabs.remove(old)
    tab = OxmlElement("w:tab")
    tab.set(qn("w:val"), "right")
    tab.set(qn("w:leader"), "dot")
    tab.set(qn("w:pos"), "8504")
    tabs.append(tab)


def add_toc_bookmark(paragraph, name, bookmark_id):
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:id"), str(bookmark_id))
    start.set(qn("w:name"), name)
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), str(bookmark_id))
    paragraph._p.insert(1 if paragraph._p.pPr is not None else 0, start)
    paragraph._p.append(end)


def locate_headings(pdf_path, headings):
    pdf = fitz.open(pdf_path)
    page_texts = [compact(page.get_text("text")) for page in pdf]
    result = {}
    missing = []
    for heading in headings:
        needle = compact(heading["chapter_title"])
        pages = [index + 1 for index, text in enumerate(page_texts) if needle in text]
        if not pages:
            missing.append(heading["chapter_title"])
        else:
            result[heading["block_id"]] = pages[-1] if len(pages) > 1 else pages[0]
    return result, missing, len(pdf)


def update_index(document, headings, pages):
    for table in document.tables:
        if not table.rows or len(table.rows[0].cells) < 4:
            continue
        headers = [cell.text.strip() for cell in table.rows[0].cells]
        if "响应文件章节" not in headers or "页码" not in headers:
            continue
        count = 0
        for row, heading in zip(table.rows[1:], headings):
            if heading["block_id"] not in pages:
                continue
            cell = row.cells[-1]
            cell.text = str(pages[heading["block_id"]])
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    set_font(run, 9)
            count += 1
        return count
    return 0


def update_toc(document, headings, pages):
    toc = next((p for p in document.paragraphs if p.text.strip() == "目录"), None)
    if toc is None:
        raise ValueError("未找到目录标题")
    existing = {}
    for paragraph in document.paragraphs:
        for bookmark in paragraph._p.findall(qn("w:bookmarkStart")):
            name = bookmark.get(qn("w:name"), "")
            if name.startswith("STATIC_TOC_"):
                existing[name] = paragraph
    field_paragraphs = []
    for paragraph in document.paragraphs:
        if any("TOC" in (node.text or "") for node in paragraph._p.iter(qn("w:instrText"))):
            field_paragraphs.append(paragraph)
    anchor = toc
    created = 0
    updated = 0
    for offset, heading in enumerate(headings, start=1):
        name = f"STATIC_TOC_{heading['block_id']}"
        page = pages[heading["block_id"]]
        if name in existing:
            paragraph = existing[name]
            updated += 1
        else:
            paragraph = document.add_paragraph()
            anchor._p.addnext(paragraph._p)
            add_toc_bookmark(paragraph, name, 5000 + offset)
            created += 1
        clear_paragraph(paragraph)
        format_toc_paragraph(paragraph, heading.get("outline_level", 0))
        run = paragraph.add_run(f"{heading['chapter_title']}\t{page}")
        set_font(run)
        anchor = paragraph
    for paragraph in field_paragraphs:
        paragraph._p.getparent().remove(paragraph._p)
    return created, updated


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bid", required=True, type=Path)
    parser.add_argument("--requirements", required=True, type=Path)
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args(argv)
    req = json.loads(args.requirements.read_text(encoding="utf-8-sig"))
    headings = req.get("section_headers") or []
    pages, missing, page_count = locate_headings(args.pdf, headings)
    if missing:
        print(json.dumps({"ok": False, "missing_headings": missing}, ensure_ascii=False))
        return 2
    document = Document(args.bid)
    index_count = update_index(document, headings, pages)
    created, updated = update_toc(document, headings, pages)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    document.save(args.out)
    reopened = Document(args.out)
    index_values = []
    for table in reopened.tables:
        if table.rows and "响应文件章节" in [c.text.strip() for c in table.rows[0].cells]:
            index_values = [row.cells[-1].text.strip() for row in table.rows[1:]]
            break
    expected = [str(pages[h["block_id"]]) for h in headings]
    has_source_index = index_count > 0
    index_consistent = (index_values == expected and index_count == len(headings)) if has_source_index else True
    result = {
        "ok": index_consistent and (created + updated) > 0,
        "has_source_index": has_source_index,
        "index_consistent": index_consistent,
        "method": "实际PDF标题定位→静态目录与索引页码→再次渲染复核",
        "source_bid": str(args.bid),
        "output_bid": str(args.out),
        "source_pdf": str(args.pdf),
        "pdf_pages": page_count,
        "heading_count": len(headings),
        "index_count": index_count,
        "toc_entries_created": created,
        "toc_entries_updated": updated,
        "pages_by_block": pages,
        "index_values": index_values,
        "expected_index_values": expected,
        "missing_headings": missing,
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": result["ok"], "pages": page_count, "headings": len(headings),
                      "toc_created": created, "toc_updated": updated,
                      "out": str(args.out)}, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 3


if __name__ == "__main__":
    sys.exit(main())
