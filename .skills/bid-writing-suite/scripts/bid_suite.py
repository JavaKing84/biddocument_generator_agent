#!/usr/bin/env python3
"""标书技能包统一入口；仅转发到包内脚本，不依赖原项目路径。"""

import subprocess
import sys
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {
    "generate": PACKAGE_ROOT / "scripts" / "generate_bid.py",
    "finalize": PACKAGE_ROOT / "scripts" / "finalize_navigation.py",
    "evaluate": PACKAGE_ROOT / "scripts" / "evaluate_bid.py",
    "check": PACKAGE_ROOT / "scripts" / "self_test.py",
    "analyze": PACKAGE_ROOT / "scripts" / "run_analyze.py",
    "form": PACKAGE_ROOT / "scripts" / "make_form.py",
    "render": PACKAGE_ROOT / "scripts" / "render_docx.py",
    "verify": PACKAGE_ROOT / "scripts" / "check_bid.py",
    "run-generate": PACKAGE_ROOT / "scripts" / "run_generate.py",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in SCRIPTS:
        print("用法：python bid_suite.py {generate|analyze|form|run-generate|render|verify|finalize|evaluate|check} [参数...]")
        print("示例：python bid_suite.py generate --tender 响应格式.docx --outdir output/项目名")
        return 2
    command = sys.argv[1]
    script = SCRIPTS[command]
    if not script.is_file():
        print(f"找不到脚本：{script}")
        return 2
    result = subprocess.run([sys.executable, "-B", str(script), *sys.argv[2:]])
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
