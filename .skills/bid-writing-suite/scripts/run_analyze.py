#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_analyze.py —— 一键编排：扫描目录 → 多格式提取 → 正文解析 + 格式解析。

用法：
  python run_analyze.py --dir <招标文件目录> --out <项目输出目录>
  或 --files a.docx b.xlsx c.pdf

产出（写入 --out）：
  正文分析.md / .json        （须知/技术规范/评分/需求清单 → 客观事实）
  格式结构.md / .json        （响应/投标文件格式 → 章节/表格/槽位草稿）
  _extract/                  （每份源文件的 blocks JSON，可复核）
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import extract as ext_mod

BODY_KW = ["公告", "须知", "采购文件", "招标文件", "技术规范", "技术规格", "评分", "评标", "评审", "需求清单", "报价单", "合同", "谈判"]
FMT_KW = ["响应文件格式", "投标文件格式", "响应要求", "格式"]


def classify(name: str) -> str:
    n = name
    for k in FMT_KW:
        if k in n:
            return "format"
    for k in BODY_KW:
        if k in n:
            return "body"
    return "body"  # 默认当正文


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", help="招标文件目录")
    ap.add_argument("--files", nargs="+", help="或直接列出文件")
    ap.add_argument("--out", required=True, help="项目输出目录")
    args = ap.parse_args()

    files: list[Path] = []
    if args.dir:
        d = Path(args.dir)
        for ext in ("*.docx", "*.xlsx", "*.pdf", "*.png", "*.jpg", "*.jpeg"):
            files.extend(d.rglob(ext))
    elif args.files:
        files = [Path(f) for f in args.files]
    files = sorted(set(files))
    if not files:
        sys.exit("没有找到可解析的文件")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    extract_dir = out / "_extract"
    extract_dir.mkdir(exist_ok=True)

    body_json, fmt_json = [], []
    for f in files:
        payload = None
        ext = f.suffix.lower()
        try:
            if ext == ".docx":
                payload = ext_mod.extract_docx(f)
            elif ext in (".xlsx", ".xlsm"):
                payload = ext_mod.extract_xlsx(f)
            elif ext == ".pdf":
                payload = ext_mod.extract_pdf(f)
            elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"):
                payload = ext_mod.extract_image(f)
            else:
                print(f"[skip] {f.name}（不支持 {ext}）")
                continue
        except Exception as e:
            print(f"[warn] {f.name} 提取失败：{e}")
            continue
        jp = extract_dir / (f.stem + ".json")
        jp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        kind = classify(f.name)
        (fmt_json if kind == "format" else body_json).append(str(jp))
        print(f"[extract] {f.name} -> {kind}")

    if body_json:
        subprocess.run([sys.executable, str(HERE / "analyze_body.py"), "--in", *body_json, "--out", str(out / "正文分析")], check=True)
    else:
        print("[warn] 无正文类文件")
    if fmt_json:
        subprocess.run([sys.executable, str(HERE / "analyze_format.py"), "--in", *fmt_json, "--out", str(out / "格式结构")], check=True)
    else:
        print("[warn] 无格式类文件")
    print(f"\n完成：正文分析 + 格式结构 已写入 {out}")


if __name__ == "__main__":
    main()
