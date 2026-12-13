#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Git 企业数据泄露检查测试。

1) 当前仓库必须通过 tools/check_git_safety.py；
2) 把企业数据加入暂存区时，检查必须失败；
3) 已跟踪文件里不得出现企业数据目录。
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "check_git_safety.py"


class GitSafetyTest(unittest.TestCase):
    def test_current_repo_passes(self):
        proc = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=str(ROOT))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_tracked_files_exclude_enterprise_data(self):
        out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=str(ROOT)).stdout
        for line in out.splitlines():
            self.assertFalse(
                line.startswith("data_workspace/project_work_data/") and not line.endswith(".keep"),
                f"企业工作区文件被跟踪：{line}",
            )
            self.assertFalse(
                line.startswith("data_workspace/enterprise_credit_data/") and not line.endswith(".keep"),
                f"企业原始资料被跟踪：{line}",
            )

    def test_staged_enterprise_file_blocks(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            subprocess.run(["git", "init", "-q"], cwd=str(tmp), check=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(tmp), check=True)
            subprocess.run(["git", "config", "user.name", "t"], cwd=str(tmp), check=True)
            target = tmp / "data_workspace" / "enterprise_credit_data" / "营业执照.txt"
            target.parent.mkdir(parents=True)
            target.write_text("示例营业执照内容", encoding="utf-8")
            subprocess.run(["git", "add", "-A"], cwd=str(tmp), check=True)
            proc = subprocess.run([sys.executable, str(SCRIPT), "--staged"],
                                  capture_output=True, text=True, cwd=str(tmp))
            self.assertEqual(proc.returncode, 1, "暂存企业资料应被拦截")
            self.assertIn("禁止入库", proc.stderr)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
