#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""enterprise_index.py —— 企业资料目录索引（只读，不复制、不上传、不改原文件）。

目标：用户把资料丢进目录后，Agent 不必逐个问"这个文件是什么"。
本脚本只读文件名/路径/大小/时间，按关键词把文件归入七个优势维度，
输出 `enterprise_index.json` 供 advantage_report.py --profile 使用。

输入：
  --dir   企业资料目录（默认 data_workspace/enterprise_credit_data）
输出：
  --out   索引 JSON（默认 <dir>/../enterprise_data_inventory.json，可用 --out 改）
退出码：0 正常；2 目录不存在。

隐私：只记录相对路径与文件名，不读取正文、不复制文件、不发送任何内容。
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

CATEGORY_RULES = (
    ("资质", ("资质", "证书", "认证", "许可证", "执照", "ISO", "CCC", "资质等级")),
    ("业绩", ("业绩", "合同", "中标", "验收", "发票", "项目", "案例", "订单")),
    ("人员", ("人员", "简历", "职称", "证书-人", "社保", "项目经理", "建造师", "团队")),
    ("技术", ("专利", "软著", "著作权", "技术", "检测报告", "试验", "研发", "方案")),
    ("财务", ("财务", "审计", "报表", "纳税", "银行", "资信", "营收", "资产负债表")),
    ("服务", ("服务", "售后", "维保", "培训", "响应", "网点", "备件")),
    ("信誉", ("荣誉", "获奖", "信用", "奖项", "表彰", "诚信", "无诉讼")),
)

TEXT_EXT = {".docx", ".doc", ".pdf", ".xlsx", ".xls", ".txt", ".md", ".jpg", ".jpeg", ".png"}


def classify(rel: str) -> str:
    low = rel.lower()
    for cat, keys in CATEGORY_RULES:
        if any(k.lower() in low for k in keys):
            return cat
    return "其他"


def main() -> int:
    ap = argparse.ArgumentParser(description="企业资料目录索引（只读）")
    ap.add_argument("--dir", default="data_workspace/enterprise_credit_data", help="企业资料目录")
    ap.add_argument("--out", help="索引 JSON 输出路径")
    args = ap.parse_args()

    root = Path(args.dir)
    if not root.is_dir():
        print(f"目录不存在：{root}")
        return 2

    files, skipped = [], []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(root))
        if p.name.startswith(".") or p.suffix.lower() not in TEXT_EXT:
            skipped.append(rel)
            continue
        files.append({
            "path": rel,
            "title": p.stem,
            "category": classify(rel),
            "ext": p.suffix.lower(),
            "size_kb": round(p.stat().st_size / 1024, 1),
            "mtime": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d"),
        })

    # 同名不同目录 → 可能重复/版本冲突，交人工裁决
    by_title: dict[str, list[str]] = {}
    for f in files:
        by_title.setdefault(f["title"], []).append(f["path"])
    conflicts = [{"title": t, "paths": paths} for t, paths in by_title.items() if len(paths) > 1]

    summary: dict[str, int] = {}
    for f in files:
        summary[f["category"]] = summary.get(f["category"], 0) + 1

    index = {
        "root": str(root),
        "scanned_at": datetime.now().isoformat(timespec="seconds"),
        "summary": {"total": len(files), "by_category": summary, "conflicts": len(conflicts)},
        "files": files,
        "conflicts": conflicts,
        "skipped": skipped,
        "note": "只索引文件名与路径，未读取正文；真实资料严禁提交到仓库。",
    }

    out = Path(args.out) if args.out else root.parent / "enterprise_data_inventory.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"企业资料索引 -> {out}（{len(files)} 个文件，"
          f"{len(conflicts)} 处同名冲突，{len(skipped)} 个非文档跳过）")
    for c in conflicts[:5]:
        print(f"[warn] 同名文件：{c['title']} → {', '.join(c['paths'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
