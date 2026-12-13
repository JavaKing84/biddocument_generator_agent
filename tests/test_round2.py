#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第二轮新增能力的回归测试：章节任务卡、veto 桥接、资料索引、DOCX 回读、条件章判定。

全部使用临时目录与虚构数据，不读取真实企业资料。
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".skills" / "bid-writing-suite" / "scripts"
FIX = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(SCRIPTS))

import chapter_plan  # noqa: E402
import generate_from_template as gft  # noqa: E402
import scoring_matrix  # noqa: E402


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class ChapterPlanTest(unittest.TestCase):
    def test_plan_aggregates_items_per_chapter(self):
        matrix = scoring_matrix.build_matrix(
            scoring_matrix.normalize_items(load("scoring.json")), load("template.json"), 63)
        plan = chapter_plan.build(matrix, load("template.json"), None)
        self.assertEqual(plan["summary"]["scoring_item_count"], 5)
        self.assertEqual(plan["summary"]["unmapped_items"], [])
        with_scores = [c for c in plan["chapters"] if c["scoring_items"]]
        self.assertTrue(with_scores, "没有章节承载评分点")
        self.assertAlmostEqual(sum(c["total_points"] for c in with_scores), 63.0, places=2)

    def test_generation_consumes_plan(self):
        template = load("template.json")
        for c in template["chapters"]:
            c["id"] = "X" + c["id"]  # 避开条件章 id 冲突，纯验证任务卡注入
        items = [{"id": "SP-900", "category": "技术", "content": "技术响应完整性",
                  "points": 9, "condition": "逐条响应", "chapter": "Xch03"}]
        matrix = scoring_matrix.build_matrix(scoring_matrix.normalize_items(items), template, 9)
        plan = chapter_plan.build(matrix, template, None)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "t.json").write_text(json.dumps(template, ensure_ascii=False), encoding="utf-8")
            (td / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPTS / "generate_from_template.py"),
                            "--template", str(td / "t.json"),
                            "--project", str(FIX / "project.json"),
                            "--plan", str(td / "plan.json"), "--out", str(td / "out")],
                           check=True, capture_output=True)
            body = "\n".join(p.read_text(encoding="utf-8") for p in (td / "out").rglob("*.md")
                             if not p.name.startswith("00_"))
            self.assertIn("SP-900", body, "评分点未进入生成正文")
            trace = json.loads((td / "out" / "00_取材清单.json").read_text(encoding="utf-8"))
            scored = [x for x in trace["chapters"] if x["scoring_items"]]
            self.assertTrue(scored, "取材清单未记录评分点")


class VetoBridgeTest(unittest.TestCase):
    def test_classify_and_keywords(self):
        sys.path.insert(0, str(SCRIPTS))
        import veto_from_analysis as v
        self.assertEqual(v.classify("未提供营业执照的，其投标将被否决")[0], "invalidBid")
        self.assertEqual(v.classify("售后服务响应时间不满足要求的扣分")[0], "rejectionItem")
        kws = v.extract_keywords("未按要求提交投标保证金的，不予受理")
        self.assertIn("投标保证金", kws)

    def test_generates_veto_json(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            analysis = {"否决条款": ["未提供营业执照的将被否决"],
                        "否决条款证据": [{"text": "未提供营业执照的将被否决", "file": "a.docx", "page": 3}]}
            (td / "a.json").write_text(json.dumps(analysis, ensure_ascii=False), encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPTS / "veto_from_analysis.py"),
                            "--analysis", str(td / "a.json"), "--out", str(td / "veto.json")], check=True)
            data = json.loads((td / "veto.json").read_text(encoding="utf-8"))
            self.assertEqual(data["items"][0]["type"], "invalidBid")
            self.assertEqual(data["items"][0]["evidence"]["page"], 3)


class ConditionalChapterTest(unittest.TestCase):
    def test_skip_by_title_not_hardcoded_id(self):
        self.assertTrue(gft.should_skip({"title": "联合体投标协议书"}, {}))
        self.assertFalse(gft.should_skip({"title": "联合体投标协议书"}, {"是否联合体投标": True}))
        self.assertFalse(gft.should_skip({"title": "技术方案", "id": "ch03"}, {}))
        self.assertTrue(gft.should_skip({"title": "授权委托书"}, {}))
        self.assertTrue(gft.should_skip({"title": "法定代表人身份证明"}, {"是否委托代理人": True}))


class EnterpriseIndexTest(unittest.TestCase):
    def test_nested_catalog_discovery(self):
        sys.path.insert(0, str(SCRIPTS))
        import enterprise_data as ed
        with tempfile.TemporaryDirectory() as td:
            nested = Path(td) / "_catalog"
            nested.mkdir()
            (nested / "enterprise_catalog.yaml").write_text(
                "items:\n  - id: company.name\n    value: 丙公司\n    status: confirmed\n",
                encoding="utf-8")
            data = ed.load(td)
            self.assertEqual(data["values"].get("company.name"), "丙公司")

    def test_index_classifies_without_copying(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "credit"
            (root / "资质").mkdir(parents=True)
            (root / "业绩").mkdir(parents=True)
            (root / "资质" / "ISO9001证书.pdf").write_bytes(b"%PDF-1.4 test")
            (root / "业绩" / "同类项目合同.docx").write_bytes(b"PK\x03\x04test")
            out = Path(td) / "index.json"
            subprocess.run([sys.executable, str(SCRIPTS / "enterprise_index.py"),
                            "--dir", str(root), "--out", str(out)], check=True)
            data = json.loads(out.read_text(encoding="utf-8"))
            cats = {f["title"]: f["category"] for f in data["files"]}
            self.assertEqual(cats["ISO9001证书"], "资质")
            self.assertEqual(cats["同类项目合同"], "业绩")
            # 只索引，不复制：原目录文件数不变
            self.assertEqual(len(list(root.rglob("*.*"))), 2)


class DocxVerifyTest(unittest.TestCase):
    def test_render_has_toc_footer_and_reopens(self):
        try:
            import docx  # noqa: F401
        except ImportError:
            self.skipTest("python-docx 未安装")
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            gen = td / "gen"
            gen.mkdir()
            (gen / "01_测试.md").write_text("# 一、投标函\n\n正文\n", encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPTS / "render_docx.py"), "--out", str(gen),
                            "--title", "测试", "--output", str(td / "a.docx")], check=True)
            proc = subprocess.run([sys.executable, str(SCRIPTS / "verify_docx.py"),
                                   "--docx", str(td / "a.docx"), "--report", str(td / "r.json")],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads((td / "r.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(report["headings"], 2)
            self.assertTrue(report["layout"][0]["footer_has_field"])


if __name__ == "__main__":
    unittest.main()
