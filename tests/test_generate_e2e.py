#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端到端合成样例：模版 + 项目数据 + 合成企业资料 → 逐章生成 → docx → 质检。

全部使用 tests/fixtures 下的合成数据，不读取任何真实企业资料。
依赖 python-docx（生成侧自带依赖）；缺失时 skip 并说明原因。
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
FIX = Path(__file__).resolve().parent / "fixtures"

try:
    import docx  # noqa: F401
    HAS_DOCX = True
except Exception:
    HAS_DOCX = False


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True, text=True, cwd=str(SCRIPTS),
    )


class EndToEndTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.credit = self.tmp / "credit"
        self.credit.mkdir()
        shutil.copy(FIX / "facts.json", self.credit / "enterprise_facts.json")
        self.out = self.tmp / "out"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_generate_check_render(self):
        proc = run("generate_from_template.py",
                   "--template", str(FIX / "template.json"),
                   "--project", str(FIX / "project.json"),
                   "--credit", str(self.credit),
                   "--out", str(self.out))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        # 1) 章节产出与取材清单
        trace = json.loads((self.out / "00_取材清单.json").read_text(encoding="utf-8"))
        self.assertTrue(trace["credit_source_files"])
        chapters = {c["chapter"]: c for c in trace["chapters"]}
        self.assertIn("投标人名称", chapters["ch01"]["from_credit"])
        bid_letter = next((self.out).rglob("*投标函*.md"))
        text = bid_letter.read_text(encoding="utf-8")
        self.assertIn("示例电气设备有限公司", text)   # 来自企业资信
        self.assertIn("壹佰贰拾叁万肆仟伍佰陆拾柒元捌角玖分", text)
        self.assertIn("示例招标单位", text)

        # 2) 质检：评分覆盖 + 废标风险分级
        report = self.tmp / "check.json"
        proc = run("check_bid.py",
                   "--template", str(FIX / "template.json"),
                   "--project", str(FIX / "project.json"),
                   "--out", str(self.out),
                   "--scoring", str(FIX / "scoring.json"),
                   "--veto", str(FIX / "veto.json"),
                   "--report", str(report))
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(data["scoring"]["item_count"], 5)
        self.assertEqual(data["veto"]["invalid_bid"], 1)
        self.assertEqual(data["veto"]["rejection_item"], 2)
        self.assertEqual(data["veto"]["risk_level"], "high")
        self.assertIn("DQ-001", data["veto"]["unresponded"])

        if not HAS_DOCX:
            self.skipTest("python-docx 未安装，跳过 docx 装配与回读")
        # 3) 装配 docx 并回读（验证不是“脚本跑通就算完成”）
        proc = run("render_docx.py", "--out", str(self.out / "商务标书"),
                   "--title", "示例项目商务标书")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        docs = list((self.out).rglob("*.docx"))
        self.assertTrue(docs, "未生成 docx")
        import docx as docx_mod
        d = docx_mod.Document(str(docs[0]))
        full = "\n".join(p.text for p in d.paragraphs)
        self.assertIn("投标函", full)
        self.assertGreater(len(d.paragraphs), 3)


if __name__ == "__main__":
    unittest.main()
