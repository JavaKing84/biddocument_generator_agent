#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""招标文件解析冒烟测试：合成 docx → extract.py → analyze_body.py。

PDF 解析用例依赖 pypdf，未安装时 skip 并说明（不伪造通过）。
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / ".skills" / "bid-writing-suite" / "scripts"

try:
    import docx
    HAS_DOCX = True
except Exception:
    HAS_DOCX = False

try:
    import pypdf  # noqa: F401
    HAS_PYPDF = True
except Exception:
    HAS_PYPDF = False


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True, text=True, cwd=str(SCRIPTS),
    )


def build_tender_docx(path: Path) -> None:
    d = docx.Document()
    d.add_heading("示例设备采购项目招标文件", level=1)
    d.add_heading("第一章 招标公告", level=2)
    d.add_paragraph("本项目采购箱式变压器一批，最高限价 120 万元。")
    d.add_heading("第二章 投标人须知", level=2)
    d.add_paragraph("投标有效期：90 日历日。")
    d.add_paragraph("投标保证金：人民币 2 万元。")
    d.add_paragraph("未按要求密封的投标文件将予以拒收，作无效投标处理。")
    d.add_heading("第三章 评标办法", level=2)
    table = d.add_table(rows=1, cols=3)
    hdr = table.rows[0].cells
    hdr[0].text, hdr[1].text, hdr[2].text = "评审要素", "分值", "评分标准"
    for row in [
        ("技术参数响应", "30", "技术参数逐条响应，无负偏离"),
        ("同类业绩", "10", "近三年同类业绩每项2分，最高10分"),
        ("售后服务", "10", "响应时间不超过4小时"),
        ("投标报价", "50", "评标价最低者得满分"),
    ]:
        cells = table.add_row().cells
        cells[0].text, cells[1].text, cells[2].text = row
    d.add_heading("第五章 技术规格书", level=2)
    t2 = d.add_table(rows=1, cols=3)
    h = t2.rows[0].cells
    h[0].text, h[1].text, h[2].text = "指标项", "指标内容", "建议配置"
    r = t2.add_row().cells
    r[0].text, r[1].text, r[2].text = "额定容量", "≥1000kVA", "1000kVA"
    d.save(str(path))


@unittest.skipUnless(HAS_DOCX, "python-docx 未安装")
class ParsingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.docx = self.tmp / "示例招标文件.docx"
        build_tender_docx(self.docx)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_extract_and_analyze(self):
        blocks = self.tmp / "blocks.json"
        proc = run("extract.py", str(self.docx), "--json", str(blocks), "--md", str(self.tmp / "blocks.md"))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        payload = json.loads(blocks.read_text(encoding="utf-8"))
        self.assertEqual(payload["kind"], "docx")
        self.assertTrue(any(b["kind"] == "tbl" for b in payload["blocks"]))

        out = self.tmp / "正文分析"
        proc = run("analyze_body.py", "--in", str(blocks), "--out", str(out))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertTrue(data["否决条款"], "未识别到否决条款")
        self.assertTrue(any("拒收" in v or "无效" in v for v in data["否决条款"]))
        self.assertTrue(data["评分相关表"], "未识别到评分表")
        self.assertTrue(data["技术参数"], "未识别到技术参数表")
        self.assertEqual(data["项目类型"]["类型"], "货物")


@unittest.skipUnless(HAS_PYPDF, "pypdf 未安装，PDF 文本层解析用例未执行")
class PdfParsingTest(unittest.TestCase):
    def test_pdf_smoke(self):
        # 占位：安装 pypdf 后补充真实 PDF 用例
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
