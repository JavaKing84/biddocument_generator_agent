#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_generate.py —— 一键生成（生成阶段编排）。

输入：标书写作要求模版.json + 已填数据.json（缺失项填写指引表单导出的）
输出：
  生成结果/
    商务标书/  （逐章 .md）
    技术标书/  （逐章 .md）
  商务标书.docx
  技术标书.docx
  （--destroy-input 时，生成后销毁 已填数据.json）

用法：
  python run_generate.py --template 标书写作要求模版.json --project 已填数据.json --out 项目目录 [--type 货物] [--destroy-input]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def main() -> None:
    ap = argparse.ArgumentParser(description="一键生成商务标书 + 技术标书")
    ap.add_argument("--template", required=True)
    ap.add_argument("--project", required=True, help="已填数据.json")
    ap.add_argument("--out", required=True, help="项目目录（生成结果写入 <out>/生成结果）")
    ap.add_argument("--type", help="工程/货物/服务")
    ap.add_argument("--plan", help="章节任务卡.json（chapter_plan.py 产出，可选）")
    ap.add_argument("--destroy-input", action="store_true", help="生成后销毁已填数据.json（隐私）")
    args = ap.parse_args()

    out = Path(args.out)
    gen_dir = out / "生成结果"

    # 1) 生成章节（商务/技术拆分 + 类型感知 + 可选销毁）
    cmd = [sys.executable, str(HERE / "generate_from_template.py"),
           "--template", args.template, "--project", args.project, "--out", str(gen_dir)]
    if args.type:
        cmd += ["--type", args.type]
    if args.plan:
        cmd += ["--plan", args.plan]
    if args.destroy_input:
        cmd += ["--destroy-input"]
    subprocess.run(cmd, check=True)

    # 2) 装配两份 docx
    title_base = out.name
    for bundle in ("商务标书", "技术标书"):
        bdir = gen_dir / bundle
        if not bdir.exists():
            print(f"[skip] 无 {bundle}")
            continue
        docx = out / f"{bundle}.docx"
        subprocess.run([sys.executable, str(HERE / "render_docx.py"),
                        "--out", str(bdir), "--title", f"{title_base}_{bundle}",
                        "--output", str(docx)], check=True)

    print(f"\n完成：")
    print(f"  - 章节：{gen_dir}/商务标书/ + 技术标书/")
    print(f"  - 文档：{(out/'商务标书.docx') if (out/'商务标书.docx').exists() else '—'} / {(out/'技术标书.docx') if (out/'技术标书.docx').exists() else '—'}")


if __name__ == "__main__":
    main()
