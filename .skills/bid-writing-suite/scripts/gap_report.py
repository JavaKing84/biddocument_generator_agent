"""根据 gaps.json 生成投标文件缺项清单，并可选校验标书正文标记。"""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.exceptions import PackageNotFoundError
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt


FONT_NAME = "宋体"
REQUIRED_FIELDS = (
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
CATEGORIES = ("缺失", "不可读", "失效", "待核", "招标输入缺失")
PRIORITIES = ("P0", "P1", "P2", "PC")
CLOSED_STATUSES = {"已解决", "已闭环", "已完成", "已销项"}
ID_PATTERN = re.compile(r"G\d{3}")
MARKER_PATTERN = re.compile(r"【缺项(G\d{3})：([^】]*)】")
DETAIL_HEADERS = ("编号", "缺了什么", "填在哪里")
DETAIL_WIDTHS_MM = (18, 64, 98)


class GapDataError(ValueError):
    """输入缺项数据不符合字段协议。"""


def display_text(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def is_blank(value):
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple, dict, set)):
        return not value
    return False


def load_gaps(path):
    with path.open("r", encoding="utf-8-sig") as handle:
        payload = json.load(handle)

    if isinstance(payload, list):
        gaps = payload
        metadata = {}
    elif isinstance(payload, dict):
        if "gaps" not in payload:
            raise GapDataError("JSON 对象必须包含 gaps 数组。")
        gaps = payload["gaps"]
        metadata = payload
    else:
        raise GapDataError("gaps.json 顶层必须是数组或包含 gaps 数组的对象。")

    if not isinstance(gaps, list):
        raise GapDataError("gaps 必须是数组；空数组表示当前无缺项。")

    normalized = []
    seen_ids = set()
    for index, item in enumerate(gaps, start=1):
        if not isinstance(item, dict):
            raise GapDataError(f"第 {index} 项缺项记录必须是 JSON 对象。")
        missing_fields = [field for field in REQUIRED_FIELDS if is_blank(item.get(field))]
        if missing_fields:
            raise GapDataError(
                f"第 {index} 项缺项记录缺少必填字段或字段为空：{', '.join(missing_fields)}。"
            )

        record = dict(item)
        for field in REQUIRED_FIELDS:
            record[field] = display_text(record[field]).strip()
        gap_id = record["id"]
        if not ID_PATTERN.fullmatch(gap_id):
            raise GapDataError(f"第 {index} 项编号 {gap_id!r} 不符合 Gnnn 格式。")
        if gap_id in seen_ids:
            raise GapDataError(f"缺项编号重复：{gap_id}。")
        seen_ids.add(gap_id)
        normalized.append(record)

    return normalized, metadata


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def now_text():
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def set_run_font(run, size=10.5, bold=None):
    run.font.name = FONT_NAME
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    run_properties = run._element.get_or_add_rPr()
    fonts = run_properties.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        run_properties.insert(0, fonts)
    for attribute in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn(f"w:{attribute}"), FONT_NAME)


def format_paragraph(paragraph, size=10.5, bold=None, alignment=None):
    if alignment is not None:
        paragraph.alignment = alignment
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.0
    for run in paragraph.runs:
        set_run_font(run, size=size, bold=bold)


def add_paragraph(document, text="", size=10.5, bold=False, alignment=None):
    paragraph = document.add_paragraph()
    if alignment is not None:
        paragraph.alignment = alignment
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.line_spacing = 1.15
    run = paragraph.add_run(text)
    set_run_font(run, size=size, bold=bold)
    return paragraph


def add_section_heading(document, text):
    paragraph = add_paragraph(document, text, size=12, bold=True)
    paragraph.paragraph_format.space_before = Pt(8)
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.keep_with_next = True
    return paragraph


def set_cell_margins(cell, top=40, left=55, bottom=40, right=55):
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.find(qn("w:tcMar"))
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for name, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = margins.find(qn(f"w:{name}"))
        if node is None:
            node = OxmlElement(f"w:{name}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_cell_text(cell, value, size=9, bold=False, alignment=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = display_text(value)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER if bold else WD_CELL_VERTICAL_ALIGNMENT.TOP
    set_cell_margins(cell)
    for paragraph in cell.paragraphs:
        format_paragraph(paragraph, size=size, bold=bold, alignment=alignment)


def shade_cell(cell, fill="D9EAF7"):
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def repeat_header(row):
    properties = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    properties.append(header)


def set_table_layout_fixed(table):
    table.autofit = False
    properties = table._tbl.tblPr
    layout = properties.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        properties.append(layout)
    layout.set(qn("w:type"), "fixed")


def make_table(document, headers, widths_mm, font_size=9):
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_layout_fixed(table)
    for column, width in zip(table.columns, widths_mm):
        column.width = Mm(width)
    header_row = table.rows[0]
    repeat_header(header_row)
    for index, (cell, header, width) in enumerate(zip(header_row.cells, headers, widths_mm)):
        cell.width = Mm(width)
        set_cell_text(cell, header, size=font_size, bold=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
        shade_cell(cell)
    return table


def add_table_row(table, values, widths_mm, font_size=9, centered_columns=()):
    cells = table.add_row().cells
    for index, (cell, value, width) in enumerate(zip(cells, values, widths_mm)):
        cell.width = Mm(width)
        alignment = WD_ALIGN_PARAGRAPH.CENTER if index in centered_columns else WD_ALIGN_PARAGRAPH.LEFT
        set_cell_text(cell, value, size=font_size, alignment=alignment)
    return cells


def add_page_number(section):
    paragraph = section.footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run("第 ")

    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    run._r.append(begin)

    run = paragraph.add_run()
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    run._r.append(instruction)

    run = paragraph.add_run()
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    run._r.append(separate)

    paragraph.add_run("1")

    run = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(end)
    paragraph.add_run(" 页")
    format_paragraph(paragraph, size=9, alignment=WD_ALIGN_PARAGRAPH.CENTER)


def ordered_counts(values, preferred):
    counts = Counter(display_text(value).strip() or "未填写" for value in values)
    ordered = [(name, counts.pop(name, 0)) for name in preferred]
    ordered.extend((name, counts[name]) for name in sorted(counts))
    return ordered


def display_location(gap):
    """把内部块号转成使用者能直接定位的章节、原文和表格行列。"""
    chapter = display_text(gap.get("chapter")).strip()
    location = display_text(gap.get("location")).strip()
    location = location.split("；全部相关引用块：", 1)[0]
    location = re.sub(r"^P\d+\s*", "", location)
    location = re.sub(
        r"T(\d+)\s+R(\d+)C(\d+)",
        lambda match: (
            f"第{int(match.group(1))}张表第{int(match.group(2))}行"
            f"第{int(match.group(3))}列"
        ),
        location,
    )
    location = re.sub(r"\bP(\d+)\b", lambda match: f"正文第{int(match.group(1))}段", location)
    if chapter and location:
        return f"{chapter}｜{location}"
    return chapter or location or "见正文对应缺项标记"


def build_report(gaps, metadata, args, output_path):
    project = args.project or display_text(metadata.get("project_name")).strip() or "未提供"
    document = Document()
    document.core_properties.title = "投标文件缺项清单（待完善稿）"
    document.core_properties.subject = project
    section = document.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.top_margin = Mm(15)
    section.bottom_margin = Mm(15)
    section.left_margin = Mm(15)
    section.right_margin = Mm(15)
    section.header_distance = Mm(6)
    section.footer_distance = Mm(6)

    normal = document.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(10.5)
    normal_fonts = normal._element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in ("ascii", "hAnsi", "eastAsia", "cs"):
        normal_fonts.set(qn(f"w:{attribute}"), FONT_NAME)
    add_page_number(section)

    title = add_paragraph(
        document,
        "投标文件缺项清单（待完善稿）",
        size=16,
        bold=True,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
    )
    title.paragraph_format.space_after = Pt(8)

    detail_table = make_table(document, DETAIL_HEADERS, DETAIL_WIDTHS_MM, font_size=9.5)
    if gaps:
        for gap in gaps:
            add_table_row(
                detail_table,
                (gap["id"], gap["missing"], display_location(gap)),
                DETAIL_WIDTHS_MM,
                font_size=9.5,
                centered_columns=(0,),
            )
    else:
        cells = detail_table.add_row().cells
        merged = cells[0].merge(cells[-1])
        set_cell_text(
            merged,
            "当前无缺项。",
            size=9.5,
            alignment=WD_ALIGN_PARAGRAPH.CENTER,
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)


def bid_paragraph_texts(bid_path):
    document = Document(bid_path)
    body = document.element.body
    for paragraph in body.iter(qn("w:p")):
        yield "".join(node.text or "" for node in paragraph.iter(qn("w:t")))


def validate_bid(bid_path, gaps, gaps_path, output_path):
    occurrences = Counter()
    for text in bid_paragraph_texts(bid_path):
        occurrences.update(match.group(1) for match in MARKER_PATTERN.finditer(text))

    all_gap_ids = {gap["id"] for gap in gaps}
    active_gap_ids = {gap["id"] for gap in gaps if gap["status"] not in CLOSED_STATUSES}
    resolved_gap_ids = all_gap_ids - active_gap_ids
    bid_ids = set(occurrences)
    missing_in_bid = sorted(active_gap_ids - bid_ids)
    unexpected_in_bid = sorted(bid_ids - active_gap_ids)
    resolved_still_in_bid = sorted(resolved_gap_ids & bid_ids)
    consistent = not missing_in_bid and not unexpected_in_bid

    result = {
        "consistent": consistent,
        "bid": str(bid_path.resolve()),
        "gaps": str(gaps_path.resolve()),
        "report": str(output_path.resolve()),
        "checked_at": now_text(),
        "gap_ids": sorted(all_gap_ids),
        "expected_bid_ids": sorted(active_gap_ids),
        "resolved_gap_ids": sorted(resolved_gap_ids),
        "bid_marker_ids": sorted(bid_ids),
        "bid_marker_occurrences": dict(sorted(occurrences.items())),
        "duplicate_bid_ids": sorted(gap_id for gap_id, count in occurrences.items() if count > 1),
        "missing_in_bid": missing_in_bid,
        "unexpected_in_bid": unexpected_in_bid,
        "resolved_still_in_bid": resolved_still_in_bid,
        "message": "bid 与 gaps 的未闭环缺项编号双向一致。" if consistent else "bid 与 gaps 的缺项编号存在差异。",
    }
    validation_path = output_path.with_suffix(".validation.json")
    with validation_path.open("w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return result, validation_path


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="读取 gaps.json，生成专业 Word 投标文件缺项清单。")
    parser.add_argument("--gaps", required=True, type=Path, help="缺项 JSON 文件路径")
    parser.add_argument("--out", required=True, type=Path, help="输出 Word 缺项清单路径")
    parser.add_argument("--source", help="源文件路径，用于来源展示及必要时计算 SHA-256")
    parser.add_argument("--project", help="项目名称，优先于 JSON 中的 project_name")
    parser.add_argument("--bid", type=Path, help="可选标书 DOCX，用于缺项编号双向校验")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        gaps, metadata = load_gaps(args.gaps)
        build_report(gaps, metadata, args, args.out)
        print(f"已生成缺项清单：{args.out.resolve()}")
        if args.bid:
            result, validation_path = validate_bid(args.bid, gaps, args.gaps, args.out)
            print(f"校验结果：{validation_path.resolve()}")
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["consistent"] else 2
        return 0
    except (GapDataError, OSError, json.JSONDecodeError, PackageNotFoundError) as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
