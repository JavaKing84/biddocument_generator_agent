#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第三轮新增能力测试：证据状态、资料索引增量、合成数据标记、安全检查规则。

全部使用合成数据，不读取真实企业资料。
"""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / ".skills" / "bid-writing-suite" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tools"))

import enterprise_index  # noqa: E402
import evidence_store as ev  # noqa: E402


class EvidenceStatusTest(unittest.TestCase):
    def test_status_branches(self):
        today = date(2026, 12, 13)
        verified = {"path": "a.pdf", "status": "verified"}
        expired = {"path": "b.pdf", "status": "verified", "expires": "2025-01-01"}
        pending = {"path": "c.pdf"}
        self.assertEqual(ev.entry_status(verified, today, set())[0], ev.VERIFIED)
        self.assertEqual(ev.entry_status(expired, today, set())[0], ev.EXPIRED)
        self.assertEqual(ev.entry_status(pending, today, set())[0], ev.PENDING)
        self.assertEqual(ev.entry_status(pending, today, {"c.pdf"})[0], ev.CONFLICT)

    def test_match_returns_evidence_and_missing(self):
        entries = [
            {"path": "资质/质量体系认证证书.pdf", "title": "质量体系认证证书", "category": "资质",
             "status": "verified", "page": 2},
            {"path": "业绩/同类项目合同.pdf", "title": "同类项目合同", "category": "业绩",
             "status": "pending"},
        ]
        items = [
            {"id": "SP-1", "category": "资质", "content": "质量管理体系认证"},
            {"id": "SP-2", "category": "财务", "content": "近三年财务审计报告"},
            {"id": "SP-3", "category": "价格", "content": "投标报价得分"},
        ]
        out = ev.match_items(items, entries, [], date(2026, 12, 13))
        by_id = {i["id"]: i for i in out}
        self.assertEqual(by_id["SP-1"]["evidence_status"], ev.VERIFIED)
        self.assertTrue(by_id["SP-1"]["enterprise_evidence"][0]["file"].startswith("资质/"))
        self.assertEqual(by_id["SP-2"]["evidence_status"], ev.MISSING)
        self.assertEqual(by_id["SP-3"]["evidence_status"], ev.NOT_REQUIRED)
        summary = ev.summarize(out)
        self.assertEqual(summary["by_status"][ev.MISSING], 1)

    def test_expired_beats_pending(self):
        entries = [{"path": "资质/安全生产许可证.pdf", "title": "安全生产许可证",
                    "category": "资质", "status": "verified", "expires": "2025-06-30"}]
        items = [{"id": "SP-9", "category": "资质", "content": "安全生产许可证"}]
        out = ev.match_items(items, entries, [], date(2026, 12, 13))
        self.assertEqual(out[0]["evidence_status"], ev.EXPIRED)


class IndexTest(unittest.TestCase):
    def test_incremental_and_expiry(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "credit"
            (root / "资质").mkdir(parents=True)
            f = root / "资质" / "认证证书（有效期至2027-12）.txt"
            f.write_text("SYNTHETIC DEMO DATA\n", encoding="utf-8")
            out = Path(td) / "idx.json"
            import subprocess
            subprocess.run([sys.executable, str(SCRIPTS / "enterprise_index.py"),
                            "--dir", str(root), "--out", str(out)], check=True, capture_output=True)
            first = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(first["files"][0]["expires"], "2027-12")
            self.assertTrue(first["files"][0]["sha256"])
            # 第二次带缓存：未变化文件复用哈希
            subprocess.run([sys.executable, str(SCRIPTS / "enterprise_index.py"),
                            "--dir", str(root), "--out", str(out), "--cache", str(out)],
                           check=True, capture_output=True)
            second = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(second["summary"]["reused_unchanged"], 1)
            self.assertEqual(second["files"][0]["sha256"], first["files"][0]["sha256"])

    def test_expiry_parser(self):
        self.assertEqual(enterprise_index.infer_expiry("证书_有效期至2026-06-30.pdf"), "2026-06-30")
        self.assertEqual(enterprise_index.infer_expiry("证书_有效期至2027年12月.pdf"), "2027-12")
        self.assertIsNone(enterprise_index.infer_expiry("普通证书.pdf"))


class SecurityRuleTest(unittest.TestCase):
    def test_forbidden_paths(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import check_git_safety as cgs
        hits = cgs.check_paths([
            "enterprise_credit_data/1-企业证照/营业执照.png",
            "private_data/业绩.pdf",
            "demo/synthetic/招标文件.md",
            "tests/fixtures/template.json",
        ])
        self.assertTrue(any("enterprise_credit_data" in h for h in hits))
        self.assertTrue(any("private_data" in h for h in hits))
        self.assertFalse(any("demo/synthetic" in h for h in hits))
        self.assertFalse(any("tests/fixtures" in h for h in hits))

    def test_synthetic_demo_marked(self):
        demo = ROOT / "demo" / "synthetic" / "招标文件.md"
        self.assertTrue(demo.is_file())
        self.assertIn("SYNTHETIC DEMO DATA", demo.read_text(encoding="utf-8")[:500])
        facts = json.loads((ROOT / "demo" / "synthetic" / "企业资料" / "enterprise_facts.json")
                           .read_text(encoding="utf-8"))
        self.assertIn("SYNTHETIC", facts["_notice"])


if __name__ == "__main__":
    unittest.main()
