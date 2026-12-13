#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评分矩阵与竞争优势分析的确定性测试（纯标准库）。"""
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


def run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True, text=True, cwd=str(SCRIPTS),
    )


class ScoringMatrixTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_matrix_covers_all_items_and_total(self):
        out = self.tmp / "matrix"
        proc = run("scoring_matrix.py", "--scoring", str(FIX / "scoring.json"),
                   "--template", str(FIX / "template.json"), "--total", "63", "--out", str(out))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["item_count"], 5)
        self.assertAlmostEqual(data["summary"]["sum_points"], 63.0)
        self.assertEqual(data["summary"]["unmapped"], [])
        self.assertAlmostEqual(data["summary"]["coverage"], 1.0)
        self.assertTrue(out.with_suffix(".md").exists())

    def test_total_mismatch_blocks(self):
        out = self.tmp / "matrix"
        proc = run("scoring_matrix.py", "--scoring", str(FIX / "scoring.json"),
                   "--template", str(FIX / "template.json"), "--total", "100", "--out", str(out))
        self.assertEqual(proc.returncode, 1)
        data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertTrue(any("不符" in p for p in data["problems"]))

    def test_category_mapping_price_to_bid_letter(self):
        out = self.tmp / "matrix"
        run("scoring_matrix.py", "--scoring", str(FIX / "scoring.json"),
            "--template", str(FIX / "template.json"), "--total", "63", "--out", str(out))
        data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
        price = next(i for i in data["items"] if i["category"] == "价格")
        self.assertEqual(price["chapter"], "ch01")


class AdvantageReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.matrix = self.tmp / "matrix"
        run("scoring_matrix.py", "--scoring", str(FIX / "scoring.json"),
            "--template", str(FIX / "template.json"), "--total", "63", "--out", str(self.matrix))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_advantages_have_evidence_and_gap_detected(self):
        out = self.tmp / "adv"
        proc = run("advantage_report.py", "--facts", str(FIX / "facts.json"),
                   "--scoring", str(self.matrix.with_suffix(".json")), "--out", str(out))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(data["summary"]["advantage_count"], 4)
        for adv in data["advantages"]:
            self.assertTrue(adv["evidence"], f"{adv['id']} 缺少证据")
            self.assertIn("候选线索", adv["statement"])
            self.assertNotIn("随附证明", adv["statement"])
        # 评分点有“服务”维度但企业资料没有 → 必须进入资料缺口
        self.assertTrue(any(g["dimension"] == "服务" for g in data["gaps"]))


if __name__ == "__main__":
    unittest.main()
