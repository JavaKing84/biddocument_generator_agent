#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第三轮新增能力测试：证据状态、资料索引增量、合成数据标记、安全检查规则。

全部使用合成数据，不读取真实企业资料。
"""
import json
import os
import subprocess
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
from generate_from_template import render_narrative  # noqa: E402


class EvidenceStatusTest(unittest.TestCase):
    def test_status_branches(self):
        today = date(2026, 12, 13)
        verified = {"path": "a.pdf", "status": "verified"}
        expired = {"path": "b.pdf", "status": "verified", "expires": "2025-01-01"}
        pending = {"path": "c.pdf"}
        self.assertEqual(ev.entry_status(verified, today, set())[0], ev.PENDING)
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
        self.assertEqual(by_id["SP-1"]["evidence_status"], ev.PENDING)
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


    def test_reviews_bind_complete_evidence_to_requirement_and_contents(self):
        item = {"id": "SP-1", "category": "业绩", "content": "同类业绩合同及验收",
                "condition": "近三年，合同和验收需同时提供"}
        sources = [{"file": name, "sha256": char * 64, "locator": locator}
                   for name, char, locator in [("合同.txt", "a", "第 1 行"), ("验收.pdf", "b", "第 2 页")]]
        entries = [{"path": s["file"], "sha256": s["sha256"]} for s in sources]
        review = {"items": {"SP-1": {"requirement_sha256": ev.requirement_fingerprint(item), "sources": sources}}}
        with tempfile.TemporaryDirectory() as temp:
            review_path = Path(temp) / "evidence_review.json"
            review_path.write_text(json.dumps(review), encoding="utf-8")
            reviews = ev.load_reviews(str(review_path))

        def match(item, entries):
            return ev.match_items([item], entries, [], date(2026, 12, 14), reviews=reviews)[0]

        verified = match(item, entries)
        self.assertEqual(verified["evidence_status"], ev.VERIFIED)
        self.assertIn("验收.pdf（第 2 页）", render_narrative({}, {"scoring_items": [verified]}))
        for changed in (entries[:1], [entries[0], {**entries[1], "sha256": "c" * 64}],
                        [entries[0], {**entries[1], "sha256": None}]):
            pending = match(item, changed)
            self.assertEqual(pending["evidence_status"], ev.PENDING)
            rendered = render_narrative({}, {"scoring_items": [pending]})
            self.assertIn("【待补", rendered)
            self.assertNotIn("合同.txt", rendered)
        updated = match({**item, "condition": "近五年，提供三份合同及验收"}, entries)
        self.assertEqual(updated["evidence_status"], ev.PENDING)
        self.assertIn("评分条款已变化", updated["evidence_review_note"])
        sources[1]["valid_until"] = "2026-12-13"
        expired = ev.match_items([item], entries, [], date(2026, 12, 14), reviews=review["items"])[0]
        self.assertEqual(expired["evidence_status"], ev.EXPIRED)

    def test_duplicates_and_mixed_pricing(self):
        entries = [
            {"path": "A/审计报告.txt", "title": "审计报告", "category": "财务", "sha256": "a" * 64},
            {"path": "B/审计报告.txt", "title": "审计报告", "category": "财务", "sha256": "a" * 64},
        ]
        item = {"id": "SP-1", "category": "商务", "content": "报价须附审计报告"}
        matched = ev.match_items([item], entries, [], date(2026, 12, 14))[0]
        self.assertEqual(matched["evidence_status"], ev.PENDING)
        self.assertEqual(len(matched["enterprise_evidence"]), 1)
        entries[1]["sha256"] = "b" * 64
        matched = ev.match_items([item], entries, [], date(2026, 12, 14))[0]
        self.assertEqual(matched["evidence_status"], ev.CONFLICT)


class IndexTest(unittest.TestCase):
    def test_incremental_and_expiry(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "credit"
            (root / "资质").mkdir(parents=True)
            f = root / "资质" / "认证证书（有效期至2027-12）.txt"
            f.write_text("SYNTHETIC DEMO DATA\n", encoding="utf-8")
            out = Path(td) / "idx.json"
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

    def test_media_filter_and_same_size_file_replacement(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "credit"
            (root / "media").mkdir(parents=True)
            (root / "media" / "附件.png").write_bytes(b"synthetic media")
            (root / "证照.png").write_bytes(b"synthetic standalone image")
            file = root / "合同.txt"
            file.write_bytes(b"version a")
            original_stat = file.stat()
            (root / "目录链接.txt").symlink_to(Path(td) / "out.json")
            out = Path(td) / "out.json"
            command = [sys.executable, str(SCRIPTS / "enterprise_index.py"), "--dir", str(root), "--out", str(out)]

            def index(*options):
                subprocess.run(command + list(options), check=True, capture_output=True)
                return {entry["path"]: entry for entry in json.loads(out.read_text(encoding="utf-8"))["files"]}

            first = index()
            self.assertEqual(set(first), {"合同.txt", "证照.png"})
            file.write_bytes(b"version b")
            os.utime(file, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))
            updated = index("--cache", str(out), "--include-media")
            self.assertNotEqual(first["合同.txt"]["sha256"], updated["合同.txt"]["sha256"])
            self.assertIn("media/附件.png", updated)
            self.assertTrue(all(e["sha256"] is None for e in index("--cache", str(out), "--no-hash").values()))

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
