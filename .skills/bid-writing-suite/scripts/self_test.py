#!/usr/bin/env python3
"""使用完全虚构的 DOCX 样例验证便携包；测试文件只写入系统临时目录。"""

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import yaml
from docx import Document
from docx.oxml.ns import qn

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
GENERATOR = PACKAGE_ROOT / "scripts" / "generate_bid.py"
EXAMPLE_FACTS = PACKAGE_ROOT / "examples" / "enterprise_facts.example.json"
CORE_SCRIPTS = (
    "generate_bid.py", "gap_report.py", "enterprise_data.py",
    "extract.py", "analyze_body.py", "analyze_format.py",
    "generate_from_template.py", "render_docx.py", "make_form.py",
    "check_bid.py", "run_generate.py", "run_analyze.py", "bid_suite.py",
    "scoring_matrix.py", "chapter_plan.py", "advantage_report.py",
    "enterprise_index.py", "evidence_store.py", "veto_from_analysis.py", "verify_docx.py",
)


def check_skill_files():
    skill_file = PACKAGE_ROOT / "SKILL.md"
    assert skill_file.is_file(), f"缺少 {skill_file}"
    text = skill_file.read_text(encoding="utf-8-sig")
    assert text.startswith("---\n"), f"frontmatter 格式错误：{skill_file}"
    frontmatter = text.split("---", 2)[1]
    metadata = yaml.safe_load(frontmatter) or {}
    assert metadata.get("name") == PACKAGE_ROOT.name, f"技能名与目录不一致：{PACKAGE_ROOT.name}"
    assert metadata.get("description"), "缺少 description"
    for link in __import__("re").findall(r"\[[^]]+\]\(([^)]+)\)", text):
        if "://" in link or link.startswith("#"):
            continue
        assert (skill_file.parent / link).is_file(), f"失效引用：SKILL.md -> {link}"
    for name in CORE_SCRIPTS:
        assert (PACKAGE_ROOT / "scripts" / name).is_file(), f"缺少核心脚本：scripts/{name}"


def add_table(document, rows):
    table = document.add_table(rows=len(rows), cols=len(rows[0]))
    table.style = "Table Grid"
    for row, values in zip(table.rows, rows):
        for cell, value in zip(row.cells, values):
            cell.text = value
    return table


def make_commercial_fixture(path):
    document = Document()
    document.add_heading("一、投标函", level=1)
    document.add_paragraph("致：示例采购人：")
    document.add_paragraph("供应商名称：____")
    document.add_paragraph("法定代表人：____")
    document.add_paragraph("日期：____")
    document.add_heading("二、供应商基本情况", level=1)
    document.add_heading("（一）供应商基本情况", level=2)
    add_table(document, [
        ["供应商名称", ""],
        ["统一社会信用代码", ""],
        ["法定代表人", ""],
        ["成立时间", ""],
        ["注册地址", ""],
    ])
    document.add_heading("三、响应表", level=1)
    add_table(document, [
        ["序号", "招标要求", "投标响应"],
        ["1", "示例要求", ""],
    ])
    document.save(path)


def make_technical_fixture(path):
    document = Document()
    document.add_paragraph("项目名称：虚构测试项目")
    document.add_paragraph("项目编号：TEST-001")
    document.add_paragraph("包号：____")
    document.add_paragraph("日期：____")
    document.add_page_break()
    document.add_heading("一、技术响应方案", level=1)
    document.add_heading("二、技术偏离表", level=1)
    add_table(document, [
        ["序号", "招标要求", "投标响应", "偏离说明"],
        ["1", "示例技术参数", "", ""],
    ])
    document.save(path)


def run_generator(tender, outdir, extra_args):
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        [sys.executable, "-B", str(GENERATOR), "--tender", str(tender), "--outdir", str(outdir), *extra_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        cwd=str(outdir.parent),
    )
    if result.returncode != 0:
        raise AssertionError(f"生成失败：\n{result.stdout}\n{result.stderr}")
    report = json.loads((outdir / "generation_report.json").read_text(encoding="utf-8"))
    assert report["success"], report
    gaps = json.loads((outdir / "gaps.json").read_text(encoding="utf-8"))["gaps"]
    gap_document = Document(outdir / "缺项清单.docx")
    assert len(gap_document.tables) == 1
    table = gap_document.tables[0]
    assert [cell.text for cell in table.rows[0].cells] == ["编号", "缺了什么", "填在哪里"]
    assert len(table.rows) == len(gaps) + 1
    return report, gaps


def check_blind_document(path):
    document = Document(path)
    text = "\n".join(p.text for p in document.paragraphs)
    text += "\n" + "\n".join(cell.text for table in document.tables for row in table.rows for cell in row.cells)
    assert "示例科技有限公司" not in text
    assert "张三" not in text
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
        assert "TOC " not in xml and "PAGE " not in xml
    for paragraph in document.element.body.iter(qn("w:p")):
        if not "".join(node.text or "" for node in paragraph.iter(qn("w:t"))):
            continue
        in_table = any(ancestor.tag == qn("w:tc") for ancestor in paragraph.iterancestors())
        spacing = paragraph.find(qn("w:pPr")).find(qn("w:spacing"))
        assert spacing.get(qn("w:line")) == ("240" if in_table else "600")
        for run in paragraph.iter(qn("w:r")):
            if not "".join(node.text or "" for node in run.iter(qn("w:t"))):
                continue
            properties = run.find(qn("w:rPr"))
            assert properties.find(qn("w:color")).get(qn("w:val")) == "000000"
            assert properties.find(qn("w:sz")).get(qn("w:val")) == ("18" if in_table else "28")


def main():
    check_skill_files()
    with tempfile.TemporaryDirectory(prefix="bid-suite-selftest-") as temporary:
        root = Path(temporary)
        commercial_dir = root / "commercial"
        technical_dir = root / "technical"
        commercial_tender = root / "commercial_fixture.docx"
        technical_tender = root / "technical_fixture.docx"
        make_commercial_fixture(commercial_tender)
        make_technical_fixture(technical_tender)

        commercial_report, commercial_gaps = run_generator(
            commercial_tender,
            commercial_dir,
            ["--enterprise-data", str(EXAMPLE_FACTS), "--complete-tender-provided"],
        )
        filled = json.loads((commercial_dir / "filled.json").read_text(encoding="utf-8"))["filled"]
        assert len(filled) >= 5, f"企业字段回填不足：{len(filled)}"
        assert any(item.get("value") == "示例科技有限公司" for item in filled)
        assert any("日期" in gap["missing"] for gap in commercial_gaps)

        technical_report, technical_gaps = run_generator(
            technical_tender,
            technical_dir,
            ["--blind-technical", "--complete-tender-provided"],
        )
        check_blind_document(technical_dir / "待完善投标文件.docx")

    print(json.dumps({
        "ok": True,
        "core_scripts": len(CORE_SCRIPTS),
        "commercial": {"enterprise_fills": len(filled), "gaps": len(commercial_gaps)},
        "technical": {"gaps": len(technical_gaps), "anonymous_and_format": "passed"},
        "note": "全部使用虚构数据和临时目录，未读取真实企业库或历史项目。",
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
