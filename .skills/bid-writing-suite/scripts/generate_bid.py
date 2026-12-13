"""基于当前响应说明 DOCX 生成保真待完善投标文件、要求矩阵和缺项数据。"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.exceptions import PackageNotFoundError
from docx.shared import Mm, Pt, RGBColor

sys.path.insert(0, str(Path(__file__).resolve().parent))
import enterprise_data


MARKER_RE = re.compile(r"【缺项(G\d{3})：([^】]*)】")
PRIMARY_RE = re.compile(r"^\s*\*?\s*([一二三四五六七八九十百零〇]+)、\s*(.+?)\s*$")
SECONDARY_RE = re.compile(r"^\s*（([一二三四五六七八九十百零〇]+)）\s*(.+?)\s*$")
PLACEHOLDER_RE = re.compile(r"[ \t\u00a0\u3000_]+")
LEGACY_RE = re.compile(r"7\s*(?:×|x|\*)\s*24|24\s*小时响应", re.IGNORECASE)
REQUIRED_GAP_FIELDS = (
    "id",
    "chapter",
    "location",
    "missing",
    "purpose",
    "basis",
    "input_type",
    "reason",
    "owner",
    "action",
    "priority",
    "status",
    "marker",
)


class GenerationError(ValueError):
    """生成或保真校验失败。"""


@dataclass
class Block:
    bid: str
    kind: str
    index: int
    order: int
    element: object
    paragraph: object = None
    table: object = None
    text: str = ""
    section_path: list = field(default_factory=list)
    heading_level: int = None
    heading_number: str = ""
    response_chapter: str = ""
    bookmark: str = ""
    existing_outline: int = None
    is_toc: bool = False
    is_static_toc: bool = False
    slot_keys: list = field(default_factory=list)


@dataclass
class Target:
    paragraph: object
    location: str
    slot_key: str


@dataclass
class GapSpec:
    block: Block
    short: str
    missing: str
    input_type: str
    purpose: str
    reason: str
    owner: str
    action: str
    priority: str = "P1"
    status: str = "待补"
    category: str = "缺失"
    requirement_category: str = "商务"
    targets: list = field(default_factory=list)
    local_order: int = 0
    location: str = ""
    basis: str = ""
    condition: str = ""
    applicability: str = ""
    slot_keys: list = field(default_factory=list)
    gid: str = ""
    requirement_id: str = ""
    marker: str = ""


class SourceModel:
    def __init__(self, document, source_path, source_sha256):
        self.document = document
        self.source_path = source_path
        self.source_sha256 = source_sha256
        self.blocks = []
        self.toc_block = None
        self.static_toc = []
        self.headings = []
        self.source_fixed_texts = []
        self.original_tables = []
        self.original_section_count = len(document.sections)
        self.has_source_index = False
        self._build()

    def _build(self):
        paragraph_map = {paragraph._p: paragraph for paragraph in self.document.paragraphs}
        table_map = {table._tbl: table for table in self.document.tables}
        p_index = 0
        t_index = 0
        for child in self.document.element.body.iterchildren():
            if child.tag == qn("w:p"):
                p_index += 1
                paragraph = paragraph_map[child]
                block = Block(
                    bid=f"P{p_index:03d}",
                    kind="P",
                    index=p_index,
                    order=len(self.blocks),
                    element=child,
                    paragraph=paragraph,
                    text=paragraph.text,
                    existing_outline=get_outline_level(paragraph),
                )
                self.blocks.append(block)
            elif child.tag == qn("w:tbl"):
                t_index += 1
                table = table_map[child]
                block = Block(
                    bid=f"T{t_index:03d}",
                    kind="T",
                    index=t_index,
                    order=len(self.blocks),
                    element=child,
                    table=table,
                    text=table_fixed_text(table),
                )
                self.blocks.append(block)

        self._locate_toc()
        current_path = []
        passed_toc = self.toc_block is None
        for block in self.blocks:
            if block is self.toc_block:
                block.is_toc = True
                block.section_path = ["目录"]
                passed_toc = True
                continue
            if block in self.static_toc:
                block.is_static_toc = True
                block.section_path = ["目录"]
                continue
            if not passed_toc:
                block.section_path = ["封面及签署"]
                continue
            if block.kind == "P":
                heading = detect_heading(block, current_path)
                if heading is not None:
                    level, number, response_chapter = heading
                    block.heading_level = level
                    block.heading_number = number
                    block.response_chapter = response_chapter
                    if level == 0 or not current_path:
                        current_path = [block.text.strip()]
                    else:
                        current_path = current_path[:level] + [block.text.strip()]
                    self.headings.append(block)
            block.section_path = list(current_path) if current_path else ["未归入编号章节"]

        static_elements = {block.element for block in self.static_toc}
        self.source_fixed_texts = []
        for paragraph in self.document.element.body.iter(qn("w:p")):
            if paragraph in static_elements:
                continue
            text = xml_text(paragraph)
            if text:
                self.source_fixed_texts.append(text)
        self.original_tables = [table_snapshot(block.table) for block in self.blocks if block.kind == "T"]
        self.has_source_index = self._detect_source_index()

    def _detect_source_index(self):
        for block in self.blocks:
            text = block.text or ""
            if "索引" in text and any(marker in text for marker in ("表", "评审", "应答", "响应文件")):
                return True
        return False

    def _locate_toc(self):
        paragraphs = [block for block in self.blocks if block.kind == "P"]
        for position, block in enumerate(paragraphs):
            if block.text.strip() == "目录":
                self.toc_block = block
                toc_position = position
                break
        else:
            return

        candidates = []
        seen = set()
        confirmed = False
        for block in paragraphs[toc_position + 1 :]:
            text = block.text.strip()
            if block.existing_outline is not None:
                confirmed = True
                break
            normalized = normalize_toc_entry(text)
            if text and (PRIMARY_RE.match(text) or SECONDARY_RE.match(text)):
                if normalized in seen:
                    confirmed = True
                    break
                seen.add(normalized)
                candidates.append(block)
                continue
            if not text:
                continue
            break
        if candidates and all(re.search(r"[…．.]{2,}", block.text) for block in candidates):
            confirmed = True
        if confirmed:
            self.static_toc = candidates

    def following_blocks(self, block):
        start = self.blocks.index(block) + 1
        for candidate in self.blocks[start:]:
            if candidate.heading_level is not None and candidate.heading_level <= (block.heading_level or 0):
                break
            yield candidate

    def anchor_paragraph(self, block):
        if block.kind == "P":
            return block.paragraph
        for row in block.table.rows:
            for cell in unique_cells(row.cells):
                for paragraph in cell.paragraphs:
                    if paragraph.text.strip():
                        return paragraph
        return block.table.cell(0, 0).paragraphs[0]


def xml_text(element):
    return "".join(node.text or "" for node in element.iter(qn("w:t")))


def table_fixed_text(table):
    return "\n".join(" | ".join(cell.text for cell in row.cells) for row in table.rows)


def table_snapshot(table):
    return {
        "rows": len(table.rows),
        "columns": len(table.columns),
        "cells": [[xml_text(cell._tc) for cell in row.cells] for row in table.rows],
        "paragraphs": [
            [[xml_text(paragraph._p) for paragraph in cell.paragraphs] for cell in row.cells]
            for row in table.rows
        ],
    }


def unique_cells(cells):
    result = []
    for cell in cells:
        if all(cell._tc is not existing._tc for existing in result):
            result.append(cell)
    return result


def normalize_toc_entry(text):
    return re.sub(r"[\s；;]+$", "", text or "")


def get_outline_level(paragraph):
    properties = paragraph._p.pPr
    if properties is None:
        return None
    outline = properties.find(qn("w:outlineLvl"))
    if outline is None:
        return None
    try:
        return int(outline.get(qn("w:val"), "0"))
    except ValueError:
        return None


def strip_heading_number(text):
    text = text.strip()
    match = PRIMARY_RE.match(text) or SECONDARY_RE.match(text)
    return match.group(2).strip() if match else text


def heading_base(text):
    base = strip_heading_number(text)
    base = re.sub(r"[（(](?:如有|适用于[^）)]*)[）)]", "", base)
    return re.sub(r"[\s；;]", "", base)


def detect_heading(block, current_path):
    text = block.text.strip()
    if not text:
        return None
    match = PRIMARY_RE.match(text)
    if match:
        if text.endswith(("。", "；", ";")) or len(text) > 80:
            return None
        return 0, match.group(1), match.group(2).strip()
    match = SECONDARY_RE.match(text)
    if match:
        return 1, f"（{match.group(1)}）", match.group(2).strip()
    if block.existing_outline is not None:
        return min(max(block.existing_outline, 0), 8), "", strip_heading_number(text)
    if (
        6 <= len(text) <= 50
        and "：" not in text
        and ":" not in text
        and re.search(r"(?:承诺书|承诺函|情况说明)$", text)
        and not text.startswith(("注", "附", "我方"))
    ):
        if current_path and heading_base(current_path[-1]) == heading_base(text):
            return None
        return min(len(current_path), 2), "", text
    return None


def section_condition(block):
    path = " / ".join(block.section_path)
    if "制造商授权书" in path:
        return "原文标明“如有”，须先确认制造商授权是否适用及替代材料是否被接受"
    if "联合体协议书" in path:
        return "须先确认招标是否接受且投标人是否采用联合体投标"
    if "授权委托书" in path:
        return "适用于有委托代理人的备选情形，须确认实际签署授权方式"
    if "法定代表人" in path and "身份证明" in path:
        return "适用于无委托代理人的备选情形，须确认实际签署授权方式"
    return ""


def chapter_text(block):
    return " > ".join(block.section_path) if block.section_path else "未归入编号章节"


def short_text(value, limit=24):
    value = re.sub(r"[【】：]", "", value or "待确认内容").strip()
    if len(value) <= limit:
        return value
    return value[: limit - 2] + "待核" if value.endswith("待核") else value[:limit]


def excerpt(value, limit=260):
    value = re.sub(r"\s+", " ", value or "").strip()
    return value if len(value) <= limit else value[: limit - 1] + "…"


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def now_text():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def write_json(path, payload):
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def derive_project_name(document, source_path, supplied):
    if supplied and supplied.strip():
        return supplied.strip()
    title = (document.core_properties.title or "").strip()
    if title:
        return title
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text and text not in {"投标文件", "目录"} and not text.startswith(("投标人", "法定代表人")):
            return text
    return re.sub(r"(?:招标)?(?:响应说明文件|响应格式|投标文件格式|格式要求)$", "", source_path.stem) or source_path.stem


def add_complex_field(paragraph, instruction, result=""):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    begin.set(qn("w:dirty"), "true")
    run._r.append(begin)

    run = paragraph.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    run._r.append(instr)

    run = paragraph.add_run()
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    run._r.append(separate)
    if result:
        paragraph.add_run(result)

    run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(end)


def has_field(element, field_name):
    pattern = re.compile(rf"(?<![A-Z]){re.escape(field_name)}(?![A-Z])", re.IGNORECASE)
    for instruction in element.iter(qn("w:instrText")):
        if pattern.search(instruction.text or ""):
            return True
    for instruction in element.iter(qn("w:fldSimple")):
        if pattern.search(instruction.get(qn("w:instr"), "")):
            return True
    return False


def ensure_update_fields(document):
    settings = document.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def ensure_page_fields(document):
    seen = set()
    added = 0
    total = 0
    for section in document.sections:
        for footer in (section.footer, section.first_page_footer, section.even_page_footer):
            element = footer._element
            identity = id(element)
            if identity in seen:
                continue
            seen.add(identity)
            total += 1
            if has_field(element, "PAGE"):
                continue
            paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
            if xml_text(paragraph._p) or list(paragraph._p.iter(qn("w:drawing"))):
                paragraph = footer.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_complex_field(paragraph, "PAGE", "1")
            for run in paragraph.runs:
                run.font.size = Pt(9)
            added += 1
    return {"unique_footer_parts": total, "page_fields_added": added}


def clear_headers_and_footers(document):
    """技术暗标不得设置页眉、页脚和页码，清空所有相关部件。"""
    seen = set()
    total = 0
    for section in document.sections:
        parts = (
            section.header, section.first_page_header, section.even_page_header,
            section.footer, section.first_page_footer, section.even_page_footer,
        )
        for part in parts:
            element = part._element
            identity = id(element)
            if identity in seen:
                continue
            seen.add(identity)
            total += 1
            for child in list(element):
                element.remove(child)
            element.append(OxmlElement("w:p"))
    return {"unique_footer_parts": total, "page_fields_added": 0, "headers_footers_cleared": total}


def apply_blind_technical_format(document):
    """执行当前招标文件的技术暗标版式；企业身份内容在此之前已禁止回填。"""
    for section in document.sections:
        section.page_width = Mm(210)
        section.page_height = Mm(297)
        section.top_margin = Mm(25)
        section.bottom_margin = Mm(20)
        section.left_margin = Mm(20)
        section.right_margin = Mm(20)
    for paragraph in document.element.body.iter(qn("w:p")):
        properties = paragraph.find(qn("w:pPr"))
        if properties is None:
            properties = OxmlElement("w:pPr")
            paragraph.insert(0, properties)
        in_table = any(ancestor.tag == qn("w:tc") for ancestor in paragraph.iterancestors())
        fmt = paragraph.get_or_add_pPr()
        spacing = fmt.find(qn("w:spacing"))
        if spacing is None:
            spacing = OxmlElement("w:spacing")
            fmt.append(spacing)
        spacing.set(qn("w:before"), "0")
        spacing.set(qn("w:after"), "0")
        spacing.set(qn("w:line"), "240" if in_table else "600")
        spacing.set(qn("w:lineRule"), "auto" if in_table else "exact")
        justification = fmt.find(qn("w:jc"))
        if justification is None:
            justification = OxmlElement("w:jc")
            fmt.append(justification)
        justification.set(qn("w:val"), "left")
        indentation = fmt.find(qn("w:ind"))
        if indentation is None:
            indentation = OxmlElement("w:ind")
            fmt.append(indentation)
        indentation.set(qn("w:firstLineChars"), "0" if in_table else "200")
        indentation.set(qn("w:firstLine"), "0" if in_table else "560")
        for run in paragraph.iter(qn("w:r")):
            run_properties = run.find(qn("w:rPr"))
            if run_properties is None:
                run_properties = OxmlElement("w:rPr")
                run.insert(0, run_properties)
            for tag in ("w:b", "w:bCs", "w:i", "w:iCs", "w:u", "w:highlight", "w:shd"):
                node = run_properties.find(qn(tag))
                if node is not None:
                    run_properties.remove(node)
            color = run_properties.find(qn("w:color"))
            if color is None:
                color = OxmlElement("w:color")
                run_properties.append(color)
            color.set(qn("w:val"), "000000")
            fonts = run_properties.find(qn("w:rFonts"))
            if fonts is None:
                fonts = OxmlElement("w:rFonts")
                run_properties.insert(0, fonts)
            for attribute in ("ascii", "hAnsi", "eastAsia", "cs"):
                fonts.set(qn(f"w:{attribute}"), "宋体")
            size = run_properties.find(qn("w:sz"))
            if size is None:
                size = OxmlElement("w:sz")
                run_properties.append(size)
            size.set(qn("w:val"), "18" if in_table else "28")
            size_cs = run_properties.find(qn("w:szCs"))
            if size_cs is None:
                size_cs = OxmlElement("w:szCs")
                run_properties.append(size_cs)
            size_cs.set(qn("w:val"), "18" if in_table else "28")
    for table in document.tables:
        table.alignment = WD_TABLE_ALIGNMENT.CENTER


def add_outline_and_bookmarks(model):
    existing_ids = []
    existing_names = set()
    for bookmark in model.document.element.iter(qn("w:bookmarkStart")):
        existing_names.add(bookmark.get(qn("w:name"), ""))
        try:
            existing_ids.append(int(bookmark.get(qn("w:id"), "0")))
        except ValueError:
            pass
    next_id = max(existing_ids or [0]) + 1
    for block in model.headings:
        paragraph = block.paragraph
        properties = paragraph._p.get_or_add_pPr()
        outline = properties.find(qn("w:outlineLvl"))
        if outline is None:
            outline = OxmlElement("w:outlineLvl")
            insert_at = len(properties)
            for index, child in enumerate(properties):
                if child.tag in {qn("w:rPr"), qn("w:sectPr"), qn("w:pPrChange")}:
                    insert_at = index
                    break
            properties.insert(insert_at, outline)
        outline.set(qn("w:val"), str(block.heading_level))

        base_name = f"SEC_{block.bid}"
        name = base_name
        suffix = 1
        while name in existing_names:
            suffix += 1
            name = f"{base_name}_{suffix}"
        existing_names.add(name)
        block.bookmark = name

        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), str(next_id))
        start.set(qn("w:name"), name)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), str(next_id))
        next_id += 1
        insert_at = 1 if paragraph._p.pPr is not None else 0
        paragraph._p.insert(insert_at, start)
        paragraph._p.append(end)


def set_repeat_table_header(row):
    properties = row._tr.get_or_add_trPr()
    header = properties.find(qn("w:tblHeader"))
    if header is None:
        header = OxmlElement("w:tblHeader")
        properties.append(header)
    header.set(qn("w:val"), "true")


def shade_cell(cell, fill="D9EAF7"):
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def format_index_cell(cell, bold=False, center=False):
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    for paragraph in cell.paragraphs:
        if center:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(0)
        for run in paragraph.runs:
            run.font.name = "宋体"
            run.font.size = Pt(9)
            run.bold = bold


def clear_paragraph_content(paragraph):
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)


def insert_navigation(model):
    document = model.document
    toc = model.toc_block
    if toc is None:
        if not model.headings:
            raise GenerationError("未找到可用于生成目录的正文标题。")
        toc_paragraph = document.add_paragraph("目录")
        toc_paragraph.paragraph_format.page_break_before = True
        model.headings[0].paragraph._p.addprevious(toc_paragraph._p)
        toc = Block("P-TOC", "P", 0, -1, toc_paragraph._p, paragraph=toc_paragraph, text="目录")
        model.toc_block = toc

    if model.has_source_index:
        index_title = document.add_paragraph()
        index_title.paragraph_format.page_break_before = True
        index_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title_run = index_title.add_run("响应文件索引表")
        title_run.bold = True
        title_run.font.name = "宋体"
        title_run.font.size = Pt(16)
        toc.paragraph._p.addprevious(index_title._p)

        table = document.add_table(rows=1, cols=4)
        try:
            table.style = "Table Grid"
        except KeyError:
            pass
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        description = OxmlElement("w:tblDescription")
        description.set(qn("w:val"), "响应文件索引表（生成导航，不是评审因素表）")
        table._tbl.tblPr.append(description)
        headers = ("序号", "响应文件章节", "对应章节号", "页码")
        for index, (cell, text) in enumerate(zip(table.rows[0].cells, headers)):
            cell.text = text
            shade_cell(cell)
            format_index_cell(cell, bold=True, center=True)
            cell.width = Mm((12, 82, 30, 20)[index])
        set_repeat_table_header(table.rows[0])

        for index, heading in enumerate(model.headings, start=1):
            cells = table.add_row().cells
            values = (str(index), heading.response_chapter, heading.heading_number or "—", "")
            for column, (cell, value) in enumerate(zip(cells, values)):
                cell.text = value
                format_index_cell(cell, center=column in {0, 2, 3})
            add_complex_field(cells[3].paragraphs[0], f"PAGEREF {heading.bookmark} \\h", "待更新")
            format_index_cell(cells[3], center=True)
        toc.paragraph._p.addprevious(table._tbl)

    if model.static_toc:
        field_paragraph = model.static_toc[0].paragraph
        first_has_structure = any(
            list(field_paragraph._p.iter(qn(tag)))
            for tag in ("w:sectPr", "w:drawing", "w:pict", "w:object", "w:br")
        )
        if first_has_structure:
            new_field_paragraph = document.add_paragraph()
            field_paragraph._p.addprevious(new_field_paragraph._p)
            for text_node in field_paragraph._p.iter(qn("w:t")):
                text_node.text = ""
            field_paragraph = new_field_paragraph
        else:
            clear_paragraph_content(field_paragraph)
        add_complex_field(field_paragraph, 'TOC \\o "1-3" \\h \\z \\u', "请在 Word 中更新目录域")
        for block in model.static_toc[1:]:
            paragraph = block.paragraph
            has_structure = any(
                list(paragraph._p.iter(qn(tag)))
                for tag in ("w:sectPr", "w:drawing", "w:pict", "w:object", "w:br")
            )
            if has_structure:
                for text_node in paragraph._p.iter(qn("w:t")):
                    text_node.text = ""
            else:
                paragraph._p.getparent().remove(paragraph._p)
    else:
        field_paragraph = document.add_paragraph()
        toc.paragraph._p.addnext(field_paragraph._p)
        add_complex_field(field_paragraph, 'TOC \\o "1-3" \\h \\z \\u', "请在 Word 中更新目录域")


def conditional_values(block, priority="P1", condition="", category="缺失"):
    condition = condition or section_condition(block)
    if condition:
        return {
            "priority": "PC",
            "status": "待核",
            "category": "待核",
            "condition": condition,
            "applicability": "待核",
        }
    return {
        "priority": priority,
        "status": "待补",
        "category": category,
        "condition": "",
        "applicability": "当前文件列示",
    }


def add_spec(model, specs, spec):
    if not spec.targets:
        target = model.anchor_paragraph(spec.block)
        slot_key = f"{spec.block.bid}.S{len(spec.block.slot_keys) + 1:02d}"
        spec.targets = [Target(target, f"{spec.block.bid} {excerpt(spec.block.text, 80)}", slot_key)]
    if not spec.location:
        spec.location = "；".join(dict.fromkeys(target.location for target in spec.targets))
    if not spec.basis:
        spec.basis = f"当前响应说明文件 {spec.block.bid}：{excerpt(spec.block.text)}"
    if not spec.condition:
        spec.condition = section_condition(spec.block)
    if not spec.applicability:
        spec.applicability = "待核" if spec.condition else "当前文件列示"
    if not spec.slot_keys:
        spec.slot_keys = [target.slot_key for target in spec.targets]
    spec.short = short_text(spec.short)
    spec.block.slot_keys.extend(key for key in spec.slot_keys if key not in spec.block.slot_keys)
    specs.append(spec)


def is_date_line(text):
    compact = re.sub(r"\s+", "", text or "").replace("：", ":")
    return bool(re.fullmatch(r"(?:日期:)?年月(?:日)?", compact))


def input_type_for(label):
    if re.search(r"报价|金额|税率|时间|期限|年龄|日期|份数|号码|编码|电话|传真|人数|资金", label):
        return "参"
    return "文"


def owner_for(label):
    if re.search(r"报价|金额|交付|交货|保证金", label):
        return "投标人报价及财务负责人"
    if re.search(r"联合体|授权|法定代表|委托|签字", label):
        return "投标人授权及法务负责人"
    if re.search(r"技术|设备|规格", label):
        return "投标人技术负责人"
    return "投标人资料负责人"


PREFIX_FIELDS = (
    (r"投标人的单位地址", "投标人单位地址"),
    (r"联合体各成员单位内部的职责分工如下", "联合体职责分工"),
    (r"所有成员单位名称", "所有成员单位名称"),
    (r"某成员单位名称", "某成员单位名称"),
    (r"联合体牵头人名称", "联合体牵头人名称"),
    (r"联合体成员名称", "联合体成员名称"),
    (r"联合体名称", "联合体名称"),
    (r"制造商名称", "制造商名称"),
    (r"制造商地址", "制造商地址"),
    (r"投标人名称", "投标人名称"),
    (r"招标人名称", "招标人名称"),
    (r"项目名称", "项目名称"),
    (r"设备名称", "设备名称"),
    (r"签字人职务", "签字人职务"),
    (r"签字人姓名", "签字人姓名"),
    (r"身份证号码|身份证号", "身份证号码"),
    (r"委托代理人信息", "委托代理人姓名、职务及身份证号码"),
    (r"包\s*号", "包号"),
    (r"日\s*期", "日期"),
    (r"邮政编码|邮编", "邮政编码"),
    (r"E-?mail|电子邮箱", "电子邮箱"),
    (r"标的名称", "标的名称"),
    (r"所属行业", "所属行业"),
    (r"制造商", "制造商名称"),
    (r"从业人员", "从业人员"),
    (r"营业收入", "营业收入"),
    (r"资产总额", "资产总额"),
    (r"企业规模", "企业规模"),
    (r"委托期限", "委托期限"),
    (r"授权期限", "授权期限"),
    (r"投标报价", "投标总报价"),
    (r"交付时间|交货期", "交付时间"),
    (r"本协议书一式", "协议书份数"),
    (r"邮政编码", "邮政编码"),
    (r"注册地址|地址", "地址"),
    (r"网址", "网址"),
    (r"电话", "电话"),
    (r"传真", "传真"),
    (r"姓名", "姓名"),
    (r"性别", "性别"),
    (r"年龄", "年龄"),
    (r"职务", "职务"),
    (r"招标人", "招标人名称"),
    (r"投标人", "投标人名称"),
)


def infer_prefix_field(before):
    compact = re.sub(r"\s+", "", before)
    if "投标保证金" in compact and compact.rfind("金额") > compact.rfind("投标保证金"):
        return "投标保证金金额"
    best = None
    for pattern, label in PREFIX_FIELDS:
        for match in re.finditer(pattern, compact):
            key = (match.end(), len(match.group(0)))
            if best is None or key > best[0]:
                best = (key, label)
    return best[1] if best else ""


def hint_field(hint, before):
    compact = re.sub(r"\s+", "", before)
    normalized = hint.strip().replace("／", "/")
    if "其他补充说明" in normalized:
        return "其他补充说明"
    if "招标人" in normalized and "代理" in normalized:
        return "招标人/代理机构名称"
    if normalized == "姓名":
        if compact.endswith("本人"):
            return "法定代表人姓名"
        if "现委托" in compact:
            return "委托代理人姓名"
        return "姓名"
    if "国家" in normalized and "地区" in normalized:
        return "国家或地区名称"
    mapping = {
        "招标人": "招标人名称",
        "投标人的单位地址": "投标人单位地址",
        "投标人名称": "投标人名称",
        "制造商名称": "制造商名称",
        "制造商地址": "制造商地址",
        "项目名称": "项目名称",
        "设备名称": "设备名称",
        "联合体名称": "联合体名称",
        "所有成员单位名称": "所有成员单位名称",
        "某成员单位名称": "某成员单位名称",
    }
    return mapping.get(normalized, normalized if re.search(r"名称|地址|期限|职责|分工", normalized) else "")


def has_actual_placeholder(text):
    return any("\t" in match.group(0) or len(match.group(0)) >= 2 for match in PLACEHOLDER_RE.finditer(text or ""))


def is_split_fixed_label(before, after):
    compact_before = re.sub(r"\s+", "", before)
    labels = ("投标人名称", "投标人", "邮政编码", "法定代表人", "委托代理人", "签字人", "网址", "电话", "传真", "地址", "日期")
    for label in labels:
        for cut in range(1, len(label)):
            if not compact_before.endswith(label[:cut]):
                continue
            remainder = r"\s*".join(re.escape(character) for character in label[cut:])
            if re.match(remainder + r"\s*[:：]", after):
                return True
    return False


def extract_inline_slots(block):
    text = block.text
    slots = []
    for match in PLACEHOLDER_RE.finditer(text):
        token = match.group(0)
        if "\t" not in token and len(token) < 2:
            continue
        before = text[: match.start()]
        after = text[match.end() :]
        compact_before = re.sub(r"\s+", "", before)
        if is_split_fixed_label(before, after):
            continue
        if re.search(r"(?:盖单位章|单位公章)[）)]$", compact_before):
            continue
        hint_match = re.match(r"^\s*[（(]([^）)]{1,40})[）)]", after)
        hint = hint_match.group(1) if hint_match else ""
        entity_before = bool(
            re.search(r"(?:投标人名称|投标人|联合体牵头人名称|联合体成员名称|制造商名称)[:：]$", compact_before)
        )
        if ("签字" in hint or "签名" in hint or "盖" in hint or "公章" in hint) and not entity_before:
            continue
        if not hint and re.match(r"^\s*[（(](?:签字|签名)", after):
            continue
        if compact_before.endswith(("签字人签名:", "签字人签名：")):
            continue
        if entity_before:
            label = infer_prefix_field(before)
        elif hint:
            label = hint_field(hint, before)
        else:
            if not compact_before or re.fullmatch(r"[\d.．、（）()…]*", compact_before):
                continue
            label = infer_prefix_field(before)
        unknown = not bool(label)
        if unknown:
            label = f"{block.bid}空位{len(slots) + 1}"
        slots.append({"position": match.start(), "end": match.end(), "label": label, "unknown": unknown})

    compact = re.sub(r"\s+", "", text)
    if re.fullmatch(r"招标人[:：]", compact):
        slots.append({"position": len(text), "end": len(text), "label": "招标人名称", "unknown": False})
    if re.search(r"(?:投标人|投标人名称)[:：](?:（单位公章）|\(单位公章\))$", compact):
        colon = max(text.find("："), text.find(":"))
        slots.append({"position": colon, "end": colon, "label": "投标人名称", "unknown": False})

    totals = Counter(slot["label"] for slot in slots)
    occurrences = Counter()
    for slot in slots:
        label = slot["label"]
        occurrences[label] += 1
        if "法定代表人" in " / ".join(block.section_path) and "身份证明" in " / ".join(block.section_path):
            if label in {"姓名", "性别", "年龄", "职务"}:
                label = f"法定代表人{label}"
                slot["label"] = label
        slot["occurrence"] = occurrences[slot["label"]]
        slot["duplicates"] = totals[slot["label"]]
    return slots


def fill_inline_value(paragraph, start, end, value):
    runs = paragraph.runs
    spans = []
    offset = 0
    for run in runs:
        text = run.text
        spans.append((run, offset, offset + len(text)))
        offset += len(text)
    inserted = False
    for run, rs, re_ in spans:
        if re_ <= start or rs >= end:
            continue
        rel_start = max(start, rs) - rs
        rel_end = min(end, re_) - rs
        original = run.text
        if not inserted:
            run.text = original[:rel_start] + value + original[rel_end:]
            inserted = True
        else:
            run.text = original[:rel_start] + original[rel_end:]
    return inserted


def record_filled(filled, block, location, label, value, field, enterprise):
    if filled is None or not value:
        return
    source = enterprise.get("source_files", [None])[0] if enterprise.get("source_files") else ""
    filled.append({
        "block_id": block.bid,
        "location": location,
        "label": label,
        "field": field,
        "value": value,
        "source": source,
    })


def add_inline_gaps(model, specs, block, enterprise=None, filled=None):
    section_path = " / ".join(block.section_path)
    slots = extract_inline_slots(block)
    # 同段多空位必须从右到左回填：前面插入值会让后面空位的字符偏移失效。
    if enterprise is not None:
        ordered = sorted(slots, key=lambda s: (s.get("end", s["position"]), s["position"]), reverse=True)
        for slot in ordered:
            label = slot["label"]
            value, field = enterprise_data.fill_for_inline_label(enterprise, label, section_path)
            if value and fill_inline_value(block.paragraph, slot["position"], slot["end"], value):
                record_filled(filled, block, f"{block.bid} inline@{slot['position']}", label, value, field, enterprise)
                slot["_filled"] = True
    for slot in slots:
        if slot.get("_filled"):
            continue
        label = slot["label"]
        duplicate = slot["duplicates"] > 1
        display = f"{label}（第{slot['occurrence']}处）" if duplicate else label
        short = f"{label}{slot['occurrence'] if duplicate else ''}"
        special_condition = "须确认是否存在需要补充说明的事项，不得自行写不适用" if label == "其他补充说明" else ""
        values = conditional_values(
            block,
            priority="P2" if re.search(r"网址|传真|电话", label) else "P1",
            condition=special_condition,
        )
        if slot["unknown"]:
            values = conditional_values(block, condition="原空位语义需结合完整招标文件人工确认")
        if "保证金" in label:
            values = conditional_values(block, priority="P0", condition=special_condition)
        if label == "其他补充说明":
            short = "其他补充说明待核"
        reason = f"当前响应格式的实际空位未填写，尚缺经核验的{display}"
        if label == "项目名称":
            reason = "当前项目名称空位未填写；源文件其他位置出现的名称仍须与完整招标文件核对后统一回填"
        action = f"提供并核验{display}，仅补入对应真实空位，保留原固定文字和编号"
        if values["status"] == "待核":
            action = f"先确认适用性及填写口径，再提供经核验的{display}；不得自行写无或不适用"
        add_spec(
            model,
            specs,
            GapSpec(
                block=block,
                short=short,
                missing=display,
                input_type=input_type_for(label),
                purpose=f"补齐“{chapter_text(block)}”中的{display}，形成真实完整的响应",
                reason=reason,
                owner=owner_for(label),
                action=action,
                requirement_category="资格" if re.search(r"身份|法定代表|联合体|授权", label) else "商务",
                local_order=slot["position"],
                **values,
            ),
        )


def signature_party(prefix, signature_index, block):
    compact = re.sub(r"\s+", "", prefix)
    patterns = (
        (r"法定代表人[（(]单位负责人[）)]或其委托代理人", "法定代表人或代理人"),
        (r"法定代表人[（(]单位负责人[）)]或委托代理人", "法定代表人或代理人"),
        (r"联合体牵头人", "联合体牵头人"),
        (r"联合体成员", "联合体成员"),
        (r"委托代理人", "委托代理人"),
        (r"法定代表人[（(]单位负责人[）)]", "法定代表人"),
        (r"制造商", "制造商"),
        (r"签字人", "签字人"),
        (r"投标人", "投标人"),
    )
    best = None
    for pattern, party in patterns:
        for match in re.finditer(pattern, compact):
            if best is None or match.end() > best[0]:
                best = (match.end(), party)
    party = best[1] if best else "投标人"
    if party == "签字人" and "制造商授权书" in " / ".join(block.section_path):
        party = "投标人签字人" if signature_index == 1 else "制造商签字人"
    return party


def add_signature_gaps(model, specs, block):
    text = block.text
    if text.strip().startswith(("注", "附")) or "之日起生效" in text or "应附" in text:
        return
    matches = list(re.finditer(r"盖单位章|单位公章|签名|[（(]\s*签字[）)]?", text))
    if not matches or ("：" not in text and ":" not in text):
        return
    party_totals = Counter()
    preliminary = []
    for index, match in enumerate(matches, start=1):
        party = signature_party(text[: match.start()], index, block)
        preliminary.append((match, party))
        party_totals[party] += 1
    party_seen = Counter()
    for match, party in preliminary:
        party_seen[party] += 1
        is_stamp = "章" in match.group(0)
        if party == "投标人" and is_stamp:
            short = "单位盖章待办"
        else:
            short = f"{party}{'盖章' if is_stamp else '签字'}待办"
        if party_totals[party] > 1:
            short = f"{party}{party_seen[party]}{'盖章' if is_stamp else '签字'}待办"
        values = conditional_values(block, priority="P1")
        action = f"由{party}的有权主体实际完成{'盖章' if is_stamp else '签字'}，核验主体、权限、角色和签署方式；不得代签、伪章或生成签署图像"
        if values["status"] == "待核":
            action = "先确认本条件章节适用；确认适用后，" + action
        add_spec(
            model,
            specs,
            GapSpec(
                block=block,
                short=short,
                missing=short,
                input_type="章",
                purpose="完成当前原文要求的真实签署，不以生成图像代替有权主体签署",
                reason="当前仅保留签署位，有权主体尚未实际完成签署",
                owner=f"{party}有权签署主体",
                action=action,
                requirement_category="签署",
                local_order=match.start(),
                **values,
            ),
        )


def add_date_gap(model, specs, block):
    values = conditional_values(block, priority="P1")
    add_spec(
        model,
        specs,
        GapSpec(
            block=block,
            short="签署日期",
            missing="实际签署日期",
            input_type="参",
            purpose="记录有权主体实际完成签署的真实日期",
            reason="原日期栏尚未填写，且日期必须由实际签署事实确定",
            owner="有权签署主体",
            action="在实际签署时填写真实日期，并核对原文要求的年月日精度；不得预填虚构日期",
            requirement_category="签署",
            local_order=0,
            **values,
        ),
    )


def has_drawing(element):
    return bool(list(element.iter(qn("w:drawing"))) or list(element.iter(qn("w:pict"))))


def nearby_drawing(model, block):
    start = model.blocks.index(block) + 1
    for candidate in model.blocks[start : start + 3]:
        if has_drawing(candidate.element):
            return True
        if candidate.text.strip() and not candidate.text.strip().startswith("注"):
            break
    return False


def evidence_semantics(block):
    text = block.text.strip()
    path = " / ".join(block.section_path)
    if "保证金" in text and "基本存款账户" in text:
        return {
            "short": "保证金及基本账户材料",
            "missing": "投标保证金缴纳材料及投标人基本存款账户开户信息材料",
            "input_type": "三方",
            "owner": "投标人财务负责人",
            "action": "提供本项目真实保证金缴纳材料和基本存款账户开户信息，核对付款主体、金额、账户及到账要求",
        }
    if "供应商资格资料内容" in path and "证明文件" in text:
        return {
            "short": "供应商资格证明文件",
            "missing": "与供应商企业性质对应的主体资格证明文件",
            "input_type": "扫",
            "owner": "投标人资格负责人",
            "action": "提供真实有效的主体资格证明文件；分支机构投标时同时核对所属法人或其他组织的证明要求",
        }
    if "同类业绩" in path and "证明材料" in text:
        return {
            "short": "同类业绩证明材料",
            "missing": "同类业绩合同及招标要求的履约证明材料",
            "input_type": "扫",
            "owner": "投标人商务负责人",
            "action": "按实际业绩提供合同及履约证明材料，核对项目主体、标的、金额、日期和关键页",
        }
    if block.heading_level is None and "节能环保" in path and "节能环保资料" in text:
        return {
            "short": "节能环保证明资料",
            "missing": "适用产品的节能产品、环境标志产品证明资料",
            "input_type": "扫",
            "owner": "投标人技术负责人",
            "action": "先确认投标产品是否属于适用情形；适用时提供与品牌型号一致且在有效状态的真实证明资料",
        }
    if "若是" in text and "监狱企业" in text and "证明文件" in text:
        return {
            "short": "监狱企业证明文件",
            "missing": "省级以上监狱管理局、戒毒管理局出具的监狱企业证明文件",
            "input_type": "三方",
            "owner": "投标人资格负责人",
            "action": "确认监狱企业情形是否适用；适用时提供有权机关出具的真实证明文件",
        }
    if re.search(r"身份证(?!明)", text) and re.search(r"附[:：]?|应附", text):
        both = "委托代理人" in text
        return {
            "short": "法定代表人及代理人身份证" if both else "法定代表人身份证",
            "missing": "法定代表人及委托代理人身份证复印件" if both else "法定代表人（单位负责人）身份证复印件",
            "input_type": "扫",
            "owner": "投标人授权负责人",
            "action": "提供真实、清晰、完整且在有效状态核验后的身份证复印件，核对人名、主体和授权关系",
        }
    if "保证金" in path and re.search(r"截图|付款凭证|付款回执", text):
        if text.startswith("提供：") or not re.search(r"提供|附[:：]|截图", text):
            return None
        return {
            "short": "本项目保证金付款截图" if "截图" in text else "保证金付款凭证",
            "missing": "本项目（本标段）真实投标保证金平台付款截图" if "截图" in text else "本项目真实投标保证金付款凭证",
            "input_type": "扫" if "截图" in text else "三方",
            "owner": "投标人财务负责人",
            "action": "提供本项目真实平台缴纳详情或付款凭证，核验项目、金额、账户、交易时间及足额到账状态；不得用示意图替代",
        }
    if not re.search(r"本表后附|应附|要求附|附[:：]?", text):
        return None
    if "联合体" in text:
        return {
            "short": "联合体签署附件",
            "missing": "联合体签署对应的身份证明或授权委托书",
            "input_type": "扫",
            "owner": "联合体授权负责人",
            "action": "按实际签字主体提供对应身份证明或授权委托书，并核对联合体各成员授权链",
        }
    if "制造商" in text and "资质" in text:
        return {
            "short": "制造商资质证明材料",
            "missing": "投标人须知要求时的投标设备制造商资质证明材料",
            "input_type": "扫",
            "owner": "投标人资格负责人",
            "action": "先依据投标人须知确认制造商资质要求，再提供对象匹配、真实有效的证书及关键页",
        }
    if "财务" in path or "3.5.2" in text:
        return {
            "short": "财务证明材料",
            "missing": "近年财务状况表后附的证明材料",
            "input_type": "扫",
            "owner": "投标人财务负责人",
            "action": "按投标人须知第3.5.2项实际要求提供完整财务证明材料，核验年度、主体、签署页及关键页",
        }
    if "代理经销商" in text or "投标设备的业绩" in text:
        return {
            "short": "投标设备业绩证明材料",
            "missing": "代理经销商适用时的投标设备业绩及证明材料",
            "input_type": "扫",
            "owner": "投标人商务负责人",
            "action": "确认代理经销商及设备业绩条件是否适用；适用时按原表提供真实业绩和对应证明材料",
        }
    if "类似项目" in path or "3.5.3" in text:
        return {
            "short": "类似项目证明材料",
            "missing": "近年完成类似项目情况表后附的证明材料",
            "input_type": "扫",
            "owner": "投标人商务负责人",
            "action": "按投标人须知第3.5.3项提供真实项目证明材料，逐项核对汇总字段与原件关键页",
        }
    if "正在供货" in path or "新承接" in path or "3.5.4" in text:
        return {
            "short": "在供新承接项目证明",
            "missing": "正在供货和新承接项目情况表后附的证明材料",
            "input_type": "扫",
            "owner": "投标人商务负责人",
            "action": "按投标人须知第3.5.4项提供真实项目证明材料，核对项目、合同和履约情况",
        }
    if "诉讼" in path or "仲裁" in path or "3.5.5" in text:
        return {
            "short": "诉讼仲裁证明材料",
            "missing": "近年诉讼及仲裁情况相关证明材料",
            "input_type": "扫",
            "owner": "投标人法务负责人",
            "action": "核实真实诉讼及仲裁情况并按须知提供证明材料；无相关情况也须核实后依招标口径说明",
        }
    if "基本情况" in path or "3.5.1" in text:
        return {
            "short": "基本情况证明材料",
            "missing": "基本情况表后附的相关资格证明材料",
            "input_type": "扫",
            "owner": "投标人资格负责人",
            "action": "按投标人须知第3.5.1项提供主体、资质和基本账户等实际要求的证明材料，并核验对象与有效期",
        }
    return None


def add_evidence_gap(model, specs, block):
    semantic = evidence_semantics(block)
    if semantic is None:
        return
    guarantee = "保证金" in " / ".join(block.section_path)
    conditional = bool(re.search(r"如果|如有|若|适用时|代理经销商", block.text)) or bool(section_condition(block))
    values = conditional_values(
        block,
        priority="P0" if guarantee else "P1",
        condition="原文含条件或备选要求，须先结合投标人须知和实际主体确认适用性" if conditional else "",
    )
    reason = "原文明确要求附后或提供，当前输入未附可核验的对应真实材料"
    if guarantee and "截图" in semantic["short"] and nearby_drawing(model, block):
        reason = "源文件邻近位置虽有一张图片，但其显示的是示意缴纳信息，不能据此确认本项目实际足额到账，仍须补本项目真实截图"
    add_spec(
        model,
        specs,
        GapSpec(
            block=block,
            short=semantic["short"],
            missing=semantic["missing"],
            input_type=semantic["input_type"],
            purpose="满足原文明示的附件/证据要求，并支持主体、对象和有效性核验",
            reason=reason,
            owner=semantic["owner"],
            action=semantic["action"],
            requirement_category="附件",
            local_order=len(block.text) + 100,
            **values,
        ),
    )


def table_title(block):
    text = block.text
    path_title = strip_heading_number(block.section_path[-1]) if block.section_path else "数据表"
    if "招标文件章节及条款号" in text and "偏差说明" in text:
        return "商务和技术偏差表"
    if "投标报价" in text and "税率" in text:
        return "报价表"
    if "排序" in text and "人员证书" in text:
        return "其他资料附表"
    if "失信行为描述" in text:
        return "失信行为表"
    return path_title


def short_table_title(title):
    if "偏差" in title:
        return "偏差表"
    if "基本情况" in title:
        return "基本情况"
    if "类似项目" in title:
        return "类似项目"
    if "正在供货" in title or "新承接" in title:
        return "在供新承接"
    if "其他资料" in title:
        return "其他资料表"
    if "失信" in title:
        return "失信行为表"
    return short_text(title, 16)


def is_header_row(row):
    texts = [re.sub(r"\s+", "", cell.text) for cell in unique_cells(row.cells)]
    if not texts:
        return False
    if texts[0] in {"序号", "排序", "招标项目编号"}:
        return True
    return "投标报价（元，含税）" in texts and "税率（%）" in texts


def is_ellipsis(value):
    value = (value or "").strip()
    return bool(value) and bool(re.fullmatch(r"[…．.]+", value))


def simplified_row_label(value):
    compact = re.sub(r"\s+", "", value or "")
    if "关联企业" in compact:
        return "关联企业情况"
    if "资质证书" in compact:
        return "资质证书"
    if "法定代表人" in compact:
        return "法定代表人"
    if "项目概况" in compact:
        return "项目概况及履约"
    return compact[:16] or "本行数据"


def table_cell_position(row, target_cell):
    for index, cell in enumerate(row.cells, start=1):
        if cell._tc is target_cell._tc:
            return index
    return 1


def fill_basic_info_table(model, block, enterprise, filled):
    table = block.table
    section_path = " / ".join(block.section_path)
    resolved = set()
    for row_index, row in enumerate(table.rows):
        cells = row.cells
        row_text = " / ".join(cell.text for cell in cells)
        recognized = []
        for col_index, cell in enumerate(cells[:-1]):
            label_text = cell.text.strip()
            if not label_text:
                continue
            label_norm = re.sub(r"\s+", "", label_text)
            # 长描述行（如“投标人须知要求…资质证书”“投标人关联企业情况…”）不是标签→值行，跳过，
            # 避免短关键词（投标人/法定代表人）误命中导致错填。
            if len(label_norm) > 16:
                continue
            field = enterprise_data.probe_table_field(label_text, row_text)
            if not field:
                continue
            recognized.append(field)
            value = enterprise_data.lookup(enterprise, field) if field != "qualifications" else enterprise_data.honors_text(enterprise)
            if not value:
                continue
            value_cell = cells[col_index + 1]
            cell_content = value_cell.text
            # 只填空值格或纯占位符格；含“类型：等级：”等说明文字的格不覆盖、不写入。
            if cell_content.strip() and not re.fullmatch(r"[\s_＿\u3000]+", cell_content):
                continue
            target = next((p for p in value_cell.paragraphs if not p.text.strip()), value_cell.paragraphs[0])
            target.add_run(value)
            record_filled(filled, block, f"{block.bid} R{row_index + 1:02d}C{col_index + 2:02d}", label_text, value, field, enterprise)
        if recognized and all(
            (enterprise_data.lookup(enterprise, f) if f != "qualifications" else enterprise_data.honors_text(enterprise))
            for f in recognized
        ):
            resolved.add(row_index)
    return resolved


def add_table_gaps(model, specs, block, enterprise=None, filled=None):
    table = block.table
    title = table_title(block)
    base = short_table_title(title)
    guarantee = "保证金" in " / ".join(block.section_path)
    resolved_rows = fill_basic_info_table(model, block, enterprise, filled) if (
        enterprise is not None and re.search(r"基本情况|基本信息", title or "")
    ) else set()
    if len(table.rows) == 1 and len(table.columns) == 1 and re.search(r"付款凭证|付款回执|开户许可证|基本存款账户", table.cell(0, 0).text):
        cell = table.cell(0, 0)
        is_account = "开户许可证" in cell.text or "基本存款账户" in cell.text
        short = "基本账户证明材料" if is_account else "保证金付款凭证"
        target_paragraph = cell.paragraphs[-1]
        target = Target(target_paragraph, f"{block.bid} R01C01 附件槽", f"{block.bid}.R01.C01")
        values = conditional_values(block, priority="P0" if guarantee else "P1")
        add_spec(
            model,
            specs,
            GapSpec(
                block=block,
                short=short,
                missing="开户许可证（基本存款账户信息）真实复印件" if is_account else "投标保证金付款凭证（银行付款回执）",
                input_type="三方",
                purpose="提供原文明示的保证金附件，并交叉核验付款账户与基本账户",
                reason="原附件槽仅有材料标题，未放入可核验的真实附件",
                owner="投标人财务负责人",
                action=(
                    "提供真实开户许可证或基本存款账户信息复印件，与投标人主体及付款账户交叉核验"
                    if is_account
                    else "提供本项目真实银行付款回执，核验金额、交易时间、付款账户和足额到账要求；不得生成或涂改凭证"
                ),
                requirement_category="附件",
                targets=[target],
                location=target.location,
                local_order=0,
                **values,
            ),
        )
        return

    header = is_header_row(table.rows[0]) if table.rows else False
    start = 1 if header else 0
    for row_index in range(start, len(table.rows)):
        if row_index in resolved_rows:
            continue
        row = table.rows[row_index]
        cells = unique_cells(row.cells)
        nonempty = [cell.text.strip() for cell in cells if cell.text.strip()]
        first_text = nonempty[0] if nonempty else ""
        extension = any(is_ellipsis(cell.text) for cell in cells)
        notes_only = bool(nonempty) and all(text in {"备注"} for text in nonempty[:1]) and len(nonempty) == 1
        targets = []
        for cell in cells:
            cell_text = cell.text
            genuinely_empty = not cell_text.strip()
            structured_placeholder = has_actual_placeholder(cell_text) or (
                header and "/" in cell_text and re.search(r"证书|姓名|编号|机构", cell_text)
            )
            if not genuinely_empty and not structured_placeholder:
                continue
            if not genuinely_empty and is_ellipsis(cell_text):
                continue
            paragraph = next((item for item in cell.paragraphs if has_actual_placeholder(item.text)), None)
            if paragraph is None:
                paragraph = next((item for item in cell.paragraphs if not item.text.strip()), cell.paragraphs[0])
            column = table_cell_position(row, cell)
            targets.append(
                Target(
                    paragraph,
                    f"{block.bid} R{row_index + 1:02d}C{column:02d}",
                    f"{block.bid}.R{row_index + 1:02d}.C{column:02d}",
                )
            )
        if not targets:
            continue
        serial = cells[0].text.strip() if cells else ""
        if header and serial and not is_ellipsis(serial):
            short = f"{base}第{serial}行"
        elif extension:
            short = f"{base}扩展行{row_index - start + 1}"
        elif header:
            short = f"{base}第{row_index - start + 1}行"
        else:
            short = f"{base}：{simplified_row_label(first_text)}"
        labels = [simplified_row_label(text) for text in nonempty if not is_ellipsis(text) and len(text) < 180]
        missing = f"{title}第{row_index + 1}行真实数据"
        if labels:
            missing += "（" + "、".join(dict.fromkeys(labels)) + "）"
        condition = ""
        if extension:
            condition = "本行为原件扩展占位行，须先确认实际数据行数，不得为凑行虚构记录"
        elif notes_only or "备注" in simplified_row_label(first_text):
            condition = "备注须依据实际事项填写，是否补充及填写口径待核"
        elif "失信行为" in title:
            condition = "本表仅在实际存在相应失信行为时填写，须先核实并选择原文明示选项"
        values = conditional_values(
            block,
            priority="P0" if guarantee else "P1",
            condition=condition,
        )
        action = "按原表该行全部列提供经核验的真实数据；同一缺项标记对应本行空位，不删除固定表头、不猜列、不改行序"
        if any("/" in cell.text and re.search(r"证书|姓名", cell.text) for cell in cells):
            action += "；含填表提示的单元格仅追加真实信息，不覆盖提示"
        owner = "投标人报价负责人" if "报价" in title else "投标人资料负责人"
        if "偏差" in title:
            owner = "投标人商务及技术负责人"
        elif "基本情况" in title:
            owner = "投标人资格负责人"
        elif "项目" in title:
            owner = "投标人商务负责人"
        elif "失信" in title:
            owner = "投标人法务负责人"
        add_spec(
            model,
            specs,
            GapSpec(
                block=block,
                short=short,
                missing=missing,
                input_type="表",
                purpose=f"补齐{title}的真实逐行响应，保持原表头、合并关系、单位和行序",
                reason="原表存在实际空数据单元格或带空位的固定填写提示，未提供对应真实数据",
                owner=owner,
                action=action,
                requirement_category="技术" if "偏差" in title else "商务",
                targets=targets,
                local_order=(row_index + 1) * 100,
                **values,
            ),
        )


def add_empty_technical_gap(model, specs, block):
    title = strip_heading_number(block.text)
    if not re.search(r"技术性能|技术指标|技术支持|技术服务|质保.*服务|服务计划", title):
        return
    following = list(model.following_blocks(block))
    has_content = any(
        candidate.kind == "T" or (candidate.kind == "P" and candidate.text.strip())
        for candidate in following
        if not candidate.is_static_toc
    )
    if has_content:
        return
    if "技术支持" in title:
        short = "技术支持资料"
        purpose = "建立实际投标产品与技术要求之间的真实支持材料链，供关键页核验"
        action = "按完整招标文件明示清单提供真实技术支持资料，登记文件名称、产品/型号对应关系、来源和关键页；不得以通用说明替代要求的证据"
        owner = "投标人技术负责人"
    elif "技术服务" in title or "质保" in title or "服务计划" in title:
        short = "技术服务及质保计划"
        purpose = "逐项形成技术服务和质保期服务响应，且所有承诺均有真实资源与输入支撑"
        action = "依据完整招标要求和经确认的企业资源编制服务计划；服务时限、频次、人员、备件、质保等参数逐项留存真实来源，不采用默认承诺"
        owner = "投标人技术及服务负责人"
    else:
        short = "技术性能详细描述"
        purpose = "逐项响应技术性能要求，建立要求指标、实际指标和证据页的对应关系"
        action = "依据完整招标文件及技术要求提供经确认的产品性能描述和实际指标，并关联真实证据页；不得编造技术参数或企业方案"
        owner = "投标人技术负责人"
    add_spec(
        model,
        specs,
        GapSpec(
            block=block,
            short=short,
            missing=f"{title}的完整真实响应内容",
            input_type="文",
            purpose=purpose,
            reason="该实际正文标题下没有实质响应文字、表格或技术支持对象，属于全空章节",
            owner=owner,
            action=action,
            requirement_category="技术",
            local_order=0,
            **conditional_values(block, priority="P1"),
        ),
    )


def add_missing_table_body_gap(model, specs, block):
    title = strip_heading_number(block.text)
    if not re.search(r"基本情况表|财务状况表|类似项目情况表|项目情况表|诉讼及仲裁情况", title):
        return
    if any(candidate.kind == "T" for candidate in model.following_blocks(block)):
        return
    financial = "财务" in title
    litigation = "诉讼" in title or "仲裁" in title
    add_spec(
        model,
        specs,
        GapSpec(
            block=block,
            short="正式表式及数据",
            missing=f"{title}的正式表式及数据",
            input_type="表",
            purpose=(
                "形成可复算并与财务证据核验的财务状况响应"
                if financial
                else "按实际情况披露诉讼及仲裁并关联证明材料"
                if litigation
                else "补齐原章节所要求的正式表式与真实数据"
            ),
            reason="当前源文件只有相关标题及填写/附证说明，未见真实表体；正式列结构不能由通用模板推定",
            owner="投标人财务负责人" if financial else "投标人法务负责人" if litigation else "投标人资料负责人",
            action="向采购输入提供方确认正式表式，并由责任人提供真实数据；缺表体只标正式表式及数据，不猜列名、列数、合并或行序",
            requirement_category="资格" if litigation else "商务",
            local_order=0,
            **conditional_values(block, priority="P1"),
        ),
    )


def add_choice_gap(model, specs, block):
    if "勾选" not in block.text or "实际情况" not in block.text:
        return
    add_spec(
        model,
        specs,
        GapSpec(
            block=block,
            short="实际情况选项待核",
            missing="依据实际失信行为情况完成原文选项勾选",
            input_type="文",
            purpose="按真实情况启用原文对应选项和表格，避免无条件选择或删除备选条款",
            reason="原文要求按实际情况勾选，当前输入没有可核验的选择结果",
            owner="投标人法务负责人",
            action="核实真实情况并由有权主体确认勾选；不得自动选择无、删除有或改写原编号",
            requirement_category="资格",
            local_order=len(block.text) + 50,
            **conditional_values(block, condition="两个原文选项须依真实情况择一，当前适用性待核"),
        ),
    )


def add_input_gaps(model, specs):
    source_name = model.source_path.name
    response_only = bool(re.search(r"响应说明|响应格式|投标文件格式|格式要求", source_name))
    groups = []
    if response_only:
        groups.append(
            (
                "完整招标文件",
                re.compile(r"招标文件"),
                "完整招标文件（当前仅有响应说明/格式）",
                "补齐当前响应格式所引用的完整招标依据，避免脱离须知、合同和技术商务要求作答",
            )
        )
    groups.extend(
        [
            (
                "投标人须知引用条款",
                re.compile(r"投标人须知"),
                "投标人须知及其被引用条款",
                "核验资格、保证金、附证、条件适用性和签署响应所依据的须知原文",
            ),
            (
                "技术规格/技术规范",
                re.compile(r"技术规格(?:书|要求)?|技术规范(?:书)?"),
                "原文引用的技术规格或技术规范",
                "形成技术性能、偏差和技术支持响应的真实要求基线",
            ),
            (
                "评审办法",
                re.compile(r"评审办法|评分办法|评分标准"),
                "原文引用的评审办法或评分标准",
                "区分响应文件索引与真实评审因素，并核验材料优先级和索引要求",
            ),
        ]
    )
    for short, pattern, missing, purpose in groups:
        refs = [block for block in model.blocks if not block.is_static_toc and pattern.search(block.text)]
        if not refs:
            continue
        first = refs[0]
        target = Target(model.anchor_paragraph(first), f"{first.bid} 首次引用处", f"{first.bid}.INPUT")
        ref_ids = "、".join(block.bid for block in refs)
        add_spec(
            model,
            specs,
            GapSpec(
                block=first,
                short=short,
                missing=missing,
                input_type="文",
                purpose=purpose,
                reason="当前仅提供响应说明文件，正文引用的该招标输入未随附，引用条款内容不能推定",
                owner="采购输入提供方",
                action="提供完整、可读且版本一致的原始文件；收到后核对全部引用条款、附件和适用条件，不以通用知识补写其内容",
                priority="P1",
                status="待补",
                category="招标输入缺失",
                requirement_category="招标输入",
                targets=[target],
                local_order=len(first.text) + 200,
                location=f"{first.bid} 首次引用处；全部相关引用块：{ref_ids}",
                basis=f"当前响应说明文件实际引用块：{ref_ids}",
                applicability="当前文件明确引用，完整性待补",
            ),
        )


def collect_gaps(model, enterprise=None, complete_tender_provided=False):
    specs = []
    filled = []
    for block in model.blocks:
        if block.is_static_toc or block.is_toc:
            continue
        if block.kind == "P":
            if block.heading_level is not None:
                add_empty_technical_gap(model, specs, block)
                add_missing_table_body_gap(model, specs, block)
            add_evidence_gap(model, specs, block)
            add_choice_gap(model, specs, block)
            if is_date_line(block.text):
                add_date_gap(model, specs, block)
            else:
                add_inline_gaps(model, specs, block, enterprise=enterprise, filled=filled)
                add_signature_gaps(model, specs, block)
        else:
            add_table_gaps(model, specs, block, enterprise=enterprise, filled=filled)
    if not complete_tender_provided:
        add_input_gaps(model, specs)
    specs.sort(key=lambda spec: (spec.block.order, spec.local_order, spec.short))

    gaps = []
    expected_occurrences = Counter()
    for index, spec in enumerate(specs, start=1):
        spec.gid = f"G{index:03d}"
        spec.requirement_id = f"R{index:03d}"
        spec.marker = f"【缺项{spec.gid}：{spec.short}】"
        for target in spec.targets:
            add_marker(target.paragraph, spec.marker)
            expected_occurrences[spec.gid] += 1
        gaps.append(
            {
                "id": spec.gid,
                "requirement_id": spec.requirement_id,
                "chapter": chapter_text(spec.block),
                "location": spec.location,
                "missing": spec.missing,
                "input_type": spec.input_type,
                "purpose": spec.purpose,
                "basis": spec.basis,
                "reason": spec.reason,
                "category": spec.category,
                "priority": spec.priority,
                "owner": spec.owner,
                "action": spec.action,
                "status": spec.status,
                "marker": spec.marker,
                "source_checked": ["当前响应说明文件"],
                "evidence": "",
                "block_id": spec.block.bid,
                "section_path": spec.block.section_path,
                "slot_keys": spec.slot_keys,
                "condition": spec.condition,
                "applicability": spec.applicability,
                "expected_marker_occurrences": len(spec.targets),
                "input_sha256": model.source_sha256,
            }
        )
    return specs, gaps, expected_occurrences, filled


def add_marker(paragraph, marker):
    trailing_page_break = None
    for original_run in reversed(paragraph.runs):
        if original_run._r.xpath('.//w:br[@w:type="page"]'):
            trailing_page_break = original_run
            break
        if original_run.text.strip():
            break
    run = paragraph.add_run(marker)
    if trailing_page_break is not None:
        paragraph._p.remove(run._element)
        trailing_page_break._r.addprevious(run._element)
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.font.name = "宋体"
    in_table = bool(list(paragraph._p.iterancestors(qn("w:tc"))))
    run.font.size = Pt(8 if in_table else 9)
    if in_table:
        for row_element in paragraph._p.iterancestors(qn("w:tr")):
            properties_row = row_element.get_or_add_trPr()
            for height in properties_row.findall(qn("w:trHeight")):
                height.set(qn("w:hRule"), "atLeast")
            break
    elif not paragraph._p.xpath('.//w:br[@w:type="page"]'):
        paragraph.paragraph_format.keep_together = True
    properties = run._element.get_or_add_rPr()
    fonts = properties.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        properties.insert(0, fonts)
    for attribute in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{attribute}"), "宋体")


def requirement_from_spec(spec):
    evidence = spec.purpose if spec.input_type in {"扫", "三方"} or spec.requirement_category == "附件" else ""
    signature = spec.action if spec.input_type == "章" else ""
    validations = ["仅使用当前来源和经核验真实输入", "固定文字、原编号和原表结构不得改写"]
    if spec.input_type == "表":
        validations.append("缺表体不得猜列；逐行数据须与原件一致")
    if spec.input_type == "章":
        validations.append("由有权主体实际签署并核验权限、主体、日期和方式")
    if spec.category == "招标输入缺失":
        validations.append("收到原始引用文件后复核全部相关条款")
    return {
        "requirement_id": spec.requirement_id,
        "category": spec.requirement_category,
        "source_clause": spec.basis,
        "requirement_text": spec.missing,
        "block_id": spec.block.bid,
        "section_path": spec.block.section_path,
        "input_types": [spec.input_type],
        "data_source": f"{spec.owner}提供并经来源、适用性、可读性和有效性核验",
        "evidence_requirement": evidence,
        "signature_requirement": signature,
        "condition": spec.condition,
        "applicability": spec.applicability,
        "validation_rules": validations,
        "status": spec.status,
        "gap_id": spec.gid,
    }


def block_type(block):
    if block.is_static_toc or block.is_toc:
        return "toc"
    if block.kind == "T":
        return "table"
    if "封面" in " / ".join(block.section_path):
        return "cover"
    signature_cue = re.search(r"盖单位章|单位公章|签名|[（(]\s*签字[）)]?", block.text)
    if is_date_line(block.text) or (signature_cue and re.search(r"[:：]", block.text)):
        return "signature"
    if re.search(r"本表后附|应附|附[:：]", block.text):
        return "evidence"
    if has_actual_placeholder(block.text):
        return "form"
    return "paragraph"


def build_requirements_payload(model, specs):
    blocks = []
    for block in model.blocks:
        condition = section_condition(block)
        item = {
            "block_id": block.bid,
            "section_path": block.section_path,
            "section_path_text": chapter_text(block),
            "source_requirement": f"当前响应说明文件 {block.bid}",
            "source_ref": "",
            "evidence_grade": "原文明示",
            "block_type": block_type(block),
            "style_role": (
                f"heading-{block.heading_level + 1}"
                if block.heading_level is not None
                else block.paragraph.style.name
                if block.kind == "P"
                else "table"
            ),
            "fixed_text": block.text,
            "slot_keys": block.slot_keys,
            "condition": condition,
            "applicability": "静态目录条目已替换为TOC域" if block.is_static_toc else "待核" if condition else "当前文件列示",
            "anchor": block.bookmark or block.bid,
            "input_sha256": model.source_sha256,
        }
        if block.kind == "T":
            original = model.original_tables[block.index - 1]
            item["table_schema"] = {
                "source": "当前DOCX真实表格",
                "row_count": original["rows"],
                "column_count": original["columns"],
                "rows": original["cells"],
                "table_schema_unknown": False,
            }
        blocks.append(item)
    headers = [
        {
            "block_id": block.bid,
            "chapter_number": block.heading_number,
            "chapter_title": block.text,
            "response_chapter": block.response_chapter,
            "section_path": block.section_path,
            "outline_level": block.heading_level,
            "bookmark": block.bookmark,
            "input_sha256": model.source_sha256,
        }
        for block in model.headings
    ]
    requirements = []
    for spec in specs:
        requirement = requirement_from_spec(spec)
        requirement["input_sha256"] = model.source_sha256
        requirements.append(requirement)
    return {
        "schema_version": "1.0",
        "project_name": None,
        "source": str(model.source_path.resolve()),
        "source_sha256": model.source_sha256,
        "input_sha256": model.source_sha256,
        "generated_at": now_text(),
        "block_id_rule": "按源DOCX正文直接子块分别顺序编号：Pnnn为段落、Tnnn为表格；新增导航不回写原编号",
        "source_paragraph_count": sum(block.kind == "P" for block in model.blocks),
        "source_table_count": sum(block.kind == "T" for block in model.blocks),
        "blocks": blocks,
        "section_headers": headers,
        "requirements": requirements,
    }


def media_hashes(path):
    with ZipFile(path) as archive:
        return {
            name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if name.startswith("word/media/")
        }


def table_matches(expected, actual_table):
    if len(actual_table.rows) != expected["rows"] or len(actual_table.columns) != expected["columns"]:
        return False
    for row_index, row in enumerate(actual_table.rows):
        for column, cell in enumerate(row.cells):
            actual_paragraphs = [xml_text(paragraph._p) for paragraph in cell.paragraphs]
            cursor = 0
            for original in expected["paragraphs"][row_index][column]:
                if not original:
                    continue
                while cursor < len(actual_paragraphs) and original not in actual_paragraphs[cursor]:
                    cursor += 1
                if cursor >= len(actual_paragraphs):
                    return False
                cursor += 1
    return True


def _subsequence(needle, haystack):
    iterator = iter(haystack)
    return all(char in iterator for char in needle)


def validate_output(output_path, source_path, model, gaps, expected_occurrences, blind_technical=False):
    result = {"docx_reopened": False}
    document = Document(output_path)
    result["docx_reopened"] = True
    with ZipFile(output_path) as archive:
        result["zip_integrity"] = archive.testzip() is None

    output_texts = [xml_text(paragraph) for paragraph in document.element.body.iter(qn("w:p"))]
    output_norm = [re.sub(r"\s+", "", text) for text in output_texts]
    missing_fixed = []
    cursor = 0
    for original in model.source_fixed_texts:
        original_norm = re.sub(r"\s+", "", original)
        while cursor < len(output_norm) and not _subsequence(original_norm, output_norm[cursor]):
            cursor += 1
        if cursor >= len(output_norm):
            missing_fixed.append(original)
            break
        cursor += 1
    result["fixed_text_sequence_preserved"] = not missing_fixed
    result["missing_fixed_texts"] = missing_fixed
    result["fixed_text_item_count"] = len(model.source_fixed_texts)
    result["static_toc_entries_removed"] = [block.text for block in model.static_toc]

    actual_tables = document.tables
    table_cursor = 0
    missing_tables = []
    for index, expected in enumerate(model.original_tables, start=1):
        while table_cursor < len(actual_tables) and not table_matches(expected, actual_tables[table_cursor]):
            table_cursor += 1
        if table_cursor >= len(actual_tables):
            missing_tables.append(f"T{index:03d}")
            break
        table_cursor += 1
    result["original_table_count"] = len(model.original_tables)
    result["output_table_count"] = len(actual_tables)
    result["original_tables_preserved"] = not missing_tables
    result["missing_original_tables"] = missing_tables
    result["section_count_preserved"] = len(document.sections) == model.original_section_count

    occurrences = Counter()
    full_markers = {}
    yellow_ok = True
    black_ok = True
    for paragraph in document.element.body.iter(qn("w:p")):
        text = xml_text(paragraph)
        for match in MARKER_RE.finditer(text):
            occurrences[match.group(1)] += 1
            full_markers.setdefault(match.group(1), set()).add(match.group(0))
        for run in paragraph.iter(qn("w:r")):
            run_text = xml_text(run)
            if MARKER_RE.search(run_text):
                highlight = run.find(qn("w:rPr") + "/" + qn("w:highlight"))
                color = run.find(qn("w:rPr") + "/" + qn("w:color"))
                if highlight is None or highlight.get(qn("w:val")) != "yellow":
                    yellow_ok = False
                if highlight is not None or color is None or color.get(qn("w:val"), "").upper() != "000000":
                    black_ok = False
    expected_ids = {gap["id"] for gap in gaps}
    actual_ids = set(occurrences)
    result["gap_ids_bidirectional_consistent"] = actual_ids == expected_ids
    result["missing_gap_ids"] = sorted(expected_ids - actual_ids)
    result["unexpected_gap_ids"] = sorted(actual_ids - expected_ids)
    result["marker_occurrences_consistent"] = occurrences == expected_occurrences
    result["expected_marker_occurrences"] = dict(sorted(expected_occurrences.items()))
    result["actual_marker_occurrences"] = dict(sorted(occurrences.items()))
    expected_markers = {gap["id"]: gap["marker"] for gap in gaps}
    result["marker_text_mismatches"] = sorted(
        gap_id for gap_id, markers in full_markers.items() if markers != {expected_markers.get(gap_id, "")}
    )
    result["all_markers_yellow"] = yellow_ok
    result["all_markers_black_without_highlight"] = black_ok

    bookmark_names = {
        bookmark.get(qn("w:name"), "") for bookmark in document.element.iter(qn("w:bookmarkStart"))
    }
    expected_bookmarks = {block.bookmark for block in model.headings}
    result["heading_bookmarks_consistent"] = expected_bookmarks <= bookmark_names
    result["missing_heading_bookmarks"] = sorted(expected_bookmarks - bookmark_names)
    instructions = [node.text or "" for node in document.element.body.iter(qn("w:instrText"))]
    pageref_names = []
    for instruction in instructions:
        pageref_names.extend(re.findall(r"PAGEREF\s+([A-Za-z0-9_]+)", instruction, re.IGNORECASE))
    result["index_pageref_count"] = len(pageref_names)
    if model.has_source_index:
        result["index_pageref_consistent"] = Counter(pageref_names) == Counter({name: 1 for name in expected_bookmarks})
    else:
        result["index_pageref_consistent"] = len(pageref_names) == 0
    result["toc_field_present"] = any(re.search(r"(?<![A-Z])TOC(?![A-Z])", text) for text in instructions)
    update = document.settings.element.find(qn("w:updateFields"))
    result["update_fields_enabled"] = update is not None and update.get(qn("w:val"), "").lower() in {"true", "1", "on"}

    footer_seen = set()
    footer_without_page = []
    for section_index, section in enumerate(document.sections, start=1):
        for kind, footer in (("default", section.footer), ("first", section.first_page_footer), ("even", section.even_page_footer)):
            identity = id(footer._element)
            if identity in footer_seen:
                continue
            footer_seen.add(identity)
            if not has_field(footer._element, "PAGE"):
                footer_without_page.append(f"S{section_index}:{kind}")
    result["all_footer_parts_have_page"] = not footer_without_page
    result["footer_parts_without_page"] = footer_without_page

    result["media_preserved"] = media_hashes(source_path) == media_hashes(output_path)
    legacy = sorted({match.group(0) for text in output_texts for match in LEGACY_RE.finditer(text)})
    result["legacy_template_content_absent"] = not legacy
    result["legacy_template_content_found"] = legacy
    required = [
        "docx_reopened",
        "zip_integrity",
        "fixed_text_sequence_preserved",
        "original_tables_preserved",
        "section_count_preserved",
        "gap_ids_bidirectional_consistent",
        "marker_occurrences_consistent",
        "heading_bookmarks_consistent",
        "index_pageref_consistent",
        "media_preserved",
        "legacy_template_content_absent",
    ]
    if blind_technical:
        result["blind_toc_absent"] = not result["toc_field_present"]
        result["blind_update_fields_disabled"] = not result["update_fields_enabled"]
        result["blind_page_fields_absent"] = len(footer_without_page) == len(footer_seen)
        required.extend((
            "all_markers_black_without_highlight",
            "blind_toc_absent",
            "blind_update_fields_disabled",
            "blind_page_fields_absent",
        ))
    else:
        required.extend(("all_markers_yellow", "toc_field_present", "update_fields_enabled", "all_footer_parts_have_page"))
    result["consistent"] = all(result[key] for key in required) and not result["marker_text_mismatches"]
    return result


def validate_gap_report(path, gaps):
    document = Document(path)
    occurrences = Counter()
    expected = {gap["id"]: gap for gap in gaps}
    mismatches = []
    expected_headers = ["编号", "缺了什么", "填在哪里"]
    if len(document.tables) != 1:
        mismatches.append(f"缺项清单应只有1个表格，实际为{len(document.tables)}个")
    else:
        table = document.tables[0]
        headers = [cell.text.strip() for cell in table.rows[0].cells]
        if headers != expected_headers:
            mismatches.append(f"表头应为{expected_headers}，实际为{headers}")
        for row in table.rows[1:]:
            values = [cell.text.strip() for cell in row.cells]
            if len(values) != 3:
                mismatches.append(f"缺项明细列数不是3：{values}")
                continue
            gap_id, missing, location = values
            if not re.fullmatch(r"G\d{3}", gap_id):
                if any(values):
                    mismatches.append(f"无效缺项行：{values}")
                continue
            occurrences[gap_id] += 1
            gap = expected.get(gap_id)
            if gap and missing != gap["missing"].strip():
                mismatches.append(f"{gap_id} 缺项内容不一致：{missing}")
            if not location:
                mismatches.append(f"{gap_id} 未填写位置")
    return {
        "docx_reopened": True,
        "word_report_gap_ids_consistent": set(occurrences) == set(expected),
        "word_report_each_gap_listed_once": all(count == 1 for count in occurrences.values()) and len(occurrences) == len(gaps),
        "word_report_marker_mismatches": mismatches,
    }


def numbering_anomalies(model):
    anomalies = []
    by_number = {}
    for block in model.headings:
        if block.heading_level == 0 and block.heading_number:
            by_number.setdefault(block.heading_number, []).append(block)
    for number, blocks in by_number.items():
        if len(blocks) > 1:
            anomalies.append(
                {
                    "type": "重复原章节号",
                    "number": number,
                    "blocks": [block.bid for block in blocks],
                    "texts": [block.text for block in blocks],
                    "handling": "原样保留，未重排、未删除、未自动改号",
                }
            )
    for block in model.blocks:
        if block.kind != "P":
            continue
        if re.search(r"（签字(?!）)", block.text):
            anomalies.append({"type": "原签署括号未闭合", "block": block.bid, "handling": "保留原文，仅追加签署待办标记"})
        if is_date_line(block.text) and "日" not in re.sub(r"\s+", "", block.text).replace("日期", ""):
            anomalies.append({"type": "原日期栏未列日", "block": block.bid, "handling": "保留原格式，补件时核对实际签署日期精度"})
    return anomalies


def run_gap_report(script_path, gaps_path, bid_path, report_path, source_path, project_name):
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"
    command = [
        sys.executable,
        str(script_path),
        "--gaps",
        str(gaps_path),
        "--out",
        str(report_path),
        "--source",
        str(source_path),
        "--project",
        project_name,
        "--bid",
        str(bid_path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=environment)
    validation_path = report_path.with_suffix(".validation.json")
    validation = None
    if validation_path.is_file():
        with validation_path.open("r", encoding="utf-8-sig") as handle:
            validation = json.load(handle)
    return completed, validation, validation_path


def generate(args):
    tender = args.tender.resolve()
    outdir = args.outdir.resolve()
    if not tender.is_file():
        raise GenerationError(f"输入文件不存在：{tender}")
    if tender.suffix.lower() != ".docx":
        raise GenerationError("--tender 必须是 DOCX 文件。")
    gap_script = Path(__file__).resolve().parent / "gap_report.py"
    if not gap_script.is_file():
        raise GenerationError(f"未找到相邻缺项报告脚本：{gap_script}")
    outdir.mkdir(parents=True, exist_ok=True)

    source_sha256 = sha256_file(tender)
    document = Document(tender)
    project_name = derive_project_name(document, tender, args.project_name)
    model = SourceModel(document, tender, source_sha256)
    add_outline_and_bookmarks(model)
    blind_technical = bool(getattr(args, "blind_technical", False))
    if blind_technical:
        footer_result = clear_headers_and_footers(document)
        enterprise = {"source_files": [], "conflicts": []}
    else:
        insert_navigation(model)
        ensure_update_fields(document)
        footer_result = ensure_page_fields(document)
        enterprise = enterprise_data.load(getattr(args, "enterprise_data", None))
    specs, gaps, expected_occurrences, filled = collect_gaps(
        model,
        enterprise=None if blind_technical else enterprise,
        complete_tender_provided=bool(getattr(args, "complete_tender_provided", False)),
    )
    if blind_technical:
        apply_blind_technical_format(document)

    requirements = build_requirements_payload(model, specs)
    requirements["project_name"] = project_name
    gaps_payload = {
        "project_name": project_name,
        "source": str(tender),
        "source_sha256": source_sha256,
        "input_sha256": source_sha256,
        "generated_at": now_text(),
        "gaps": gaps,
    }
    for gap in gaps:
        empty = [field for field in REQUIRED_GAP_FIELDS if not str(gap.get(field, "")).strip()]
        if empty:
            raise GenerationError(f"{gap.get('id')} 缺项必填字段为空：{empty}")

    bid_path = outdir / "待完善投标文件.docx"
    gaps_path = outdir / "gaps.json"
    requirements_path = outdir / "requirements.json"
    filled_path = outdir / "filled.json"
    generation_path = outdir / "generation_report.json"
    gap_report_path = outdir / "缺项清单.docx"
    document.save(bid_path)
    write_json(gaps_path, gaps_payload)
    write_json(requirements_path, requirements)
    write_json(filled_path, {
        "project_name": project_name,
        "source": str(tender),
        "generated_at": now_text(),
        "enterprise_sources": enterprise.get("source_files", []),
        "enterprise_conflicts": enterprise.get("conflicts", []),
        "filled": filled,
    })

    validation = validate_output(
        bid_path, tender, model, gaps, expected_occurrences, blind_technical=blind_technical
    )
    completed, external_validation, external_validation_path = run_gap_report(
        gap_script, gaps_path, bid_path, gap_report_path, tender, project_name
    )
    if completed.returncode not in {0, 2}:
        raise GenerationError(f"gap_report.py 执行失败：{completed.stdout}\n{completed.stderr}")
    word_report_validation = validate_gap_report(gap_report_path, gaps)
    success = (
        validation["consistent"]
        and completed.returncode == 0
        and external_validation is not None
        and external_validation.get("consistent") is True
        and word_report_validation["word_report_gap_ids_consistent"]
        and word_report_validation["word_report_each_gap_listed_once"]
        and not word_report_validation["word_report_marker_mismatches"]
    )
    report = {
        "success": success,
        "project_name": project_name,
        "source": str(tender),
        "source_sha256": source_sha256,
        "generated_at": now_text(),
        "generator": str(Path(__file__).resolve()),
        "outputs": {
            "bid": str(bid_path),
            "gaps": str(gaps_path),
            "requirements": str(requirements_path),
            "filled": str(filled_path),
            "generation_report": str(generation_path),
            "gap_report": str(gap_report_path),
            "gap_report_validation": str(external_validation_path),
        },
        "counts": {
            "source_paragraphs": sum(block.kind == "P" for block in model.blocks),
            "source_tables": len(model.original_tables),
            "output_tables_including_index": validation["output_table_count"],
            "source_sections": model.original_section_count,
            "section_headers": len(model.headings),
            "gaps": len(gaps),
            "enterprise_filled": len(filled),
            "status": dict(Counter(gap["status"] for gap in gaps)),
            "category": dict(Counter(gap["category"] for gap in gaps)),
            "priority": dict(Counter(gap["priority"] for gap in gaps)),
        },
        "navigation": {
            "blind_technical": blind_technical,
            "has_source_index": model.has_source_index,
            "index_title": "响应文件索引表" if model.has_source_index else None,
            "index_is_evaluation_factors": False,
            "index_pageref_fields": validation["index_pageref_count"],
            "toc_static_entries_replaced": [block.text for block in model.static_toc],
            "footer": footer_result,
            "updateFields": True,
        },
        "enterprise": {
            "sources": enterprise.get("source_files", []),
            "conflicts": enterprise.get("conflicts", []),
            "filled_count": len(filled),
            "filled_by_field": dict(Counter(item.get("field", "") for item in filled)),
        },
        "numbering_anomalies_preserved": numbering_anomalies(model),
        "validation": validation,
        "gap_report_subprocess": {
            "returncode": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "bid_gaps_bidirectional_validation": external_validation,
        },
        "word_report_validation": word_report_validation,
    }
    write_json(generation_path, report)
    print(
        json.dumps(
            {
                "success": success,
                "output": str(bid_path),
                "gaps": len(gaps),
                "source_tables": len(model.original_tables),
                "section_headers": len(model.headings),
                "gap_report_returncode": completed.returncode,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if success else 2


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="按原响应说明 DOCX 生成保真待完善投标文件及缺项闭环文件。")
    parser.add_argument("--tender", required=True, type=Path, help="当前招标响应说明/格式 DOCX（只读加载）")
    parser.add_argument("--outdir", required=True, type=Path, help="输出目录")
    parser.add_argument("--project-name", help="项目名称；未提供时从当前文件封面或元数据提取")
    parser.add_argument("--enterprise-data", type=Path, help="企业数据文件/目录；未提供时按约定路径自动发现（仅回填 confirmed 稳定信息）")
    parser.add_argument("--blind-technical", action="store_true", help="技术暗标模式：不设目录/页眉页脚页码，不回填企业身份，黑色宋体四号、固定30磅行距")
    parser.add_argument("--complete-tender-provided", action="store_true", help="完整招标文件已提供；不再把响应格式中的招标文件引用误报为缺失输入")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        return generate(args)
    except (GenerationError, OSError, PackageNotFoundError, json.JSONDecodeError) as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
