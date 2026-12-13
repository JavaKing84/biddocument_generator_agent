#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一测试入口：python tests/run_tests.py [-v]

使用标准库 unittest，不新增依赖。缺少可选依赖的用例会 skip 并说明原因。
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    suite = unittest.defaultTestLoader.discover(str(ROOT), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
