#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""enterprise_index.py —— 企业资料目录索引（只读，不复制、不上传、不改原文件）。

目标：用户把资料丢进目录后，Agent 不必逐个问"这个文件是什么"。
本脚本只读文件名/路径/大小/时间/哈希，按关键词把文件归入优势维度，
输出索引 JSON 供 evidence_store.py / advantage_report.py 使用。

特性：
  - 增量扫描：--cache 旧索引，未变化文件（精确大小、mtime 和 ctime 相同）直接复用，不重算哈希
  - 内容指纹：sha256，用于识别重复文件与后续核验
  - 有效期推断：文件名含“有效期至 2026-12”等写法时记录 expires，供过期检查
  - 同名/同哈希冲突单独列出，交人工裁决

隐私：只记录相对路径与文件名，不读取正文、不复制文件、不发送任何内容。
索引默认写到资料目录的上一级，禁止提交到仓库（.gitignore 已覆盖）。

用法：
  python enterprise_index.py --dir 企业资料目录 [--out 私有索引.json] [--cache 旧索引.json] [--no-hash]
退出码：0 正常；2 目录不存在。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

CATEGORY_RULES = (
    ("资质", ("资质", "证书", "认证", "许可证", "执照", "ISO", "CCC")),
    ("业绩", ("业绩", "合同", "中标", "验收", "发票", "案例", "订单")),
    ("人员", ("人员", "简历", "职称", "社保", "项目经理", "建造师", "团队")),
    ("技术", ("专利", "软著", "著作权", "技术", "检测报告", "试验", "研发", "参数")),
    ("财务", ("财务", "审计", "报表", "纳税", "银行", "资信", "营收", "资产负债")),
    ("服务", ("服务", "售后", "维保", "培训", "响应", "网点", "备件")),
    ("信誉", ("荣誉", "获奖", "信用", "奖项", "表彰", "诚信", "诉讼")),
    ("生产", ("生产", "产能", "厂房", "场地", "设备", "工艺", "工序")),
)

TEXT_EXT = {".docx", ".doc", ".pdf", ".xlsx", ".xls", ".txt", ".md",
            ".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}

EXPIRY_RX = re.compile(r"有效期[至到]?\s*(\d{4})[-年./](\d{1,2})(?:[-月./](\d{1,2}))?")


def classify(rel: str) -> str:
    low = rel.lower()
    for cat, keys in CATEGORY_RULES:
        if any(k.lower() in low for k in keys):
            return cat
    return "待识别"


def infer_expiry(name: str) -> str | None:
    m = EXPIRY_RX.search(name)
    if not m:
        return None
    y, mo, d = m.group(1), m.group(2), m.group(3)
    return f"{y}-{int(mo):02d}" + (f"-{int(d):02d}" if d else "")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="企业资料目录索引（只读）")
    ap.add_argument("--dir", default="data_workspace/enterprise_credit_data", help="企业资料目录")
    ap.add_argument("--out", help="索引 JSON 输出路径")
    ap.add_argument("--cache", help="上一次索引（增量扫描）")
    ap.add_argument("--no-hash", action="store_true", help="不计算 sha256（大目录可提速）")
    ap.add_argument("--include-media", action="store_true", help="包含 media 子目录中的解包素材")
    args = ap.parse_args()

    root = Path(args.dir).resolve()
    if not root.is_dir():
        print(f"目录不存在：{root}")
        return 2

    cache: dict[str, dict] = {}
    if args.cache and Path(args.cache).is_file():
        try:
            old = json.loads(Path(args.cache).read_text(encoding="utf-8"))
            if Path(old["root"]).resolve() == root:
                cache = {f["path"]: f for f in old.get("files", []) if f.get("path")}
        except Exception:
            cache = {}

    files, skipped, reused = [], [], 0
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not p.is_file():
            continue
        relative = p.relative_to(root)
        rel = relative.as_posix()
        is_media = any(part.lower() == "media" for part in relative.parts[:-1])
        if (any(part.startswith(".") for part in relative.parts)
                or p.suffix.lower() not in TEXT_EXT or (is_media and not args.include_media)):
            skipped.append(rel)
            continue
        st = p.stat()
        prev = cache.get(rel)
        fingerprint = {"size_bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns}
        unchanged = prev and all(prev.get(key) == value for key, value in fingerprint.items())
        digest = prev.get("sha256") if unchanged and not args.no_hash else None
        if digest is None and not args.no_hash:
            digest = sha256(p)
        if unchanged:
            reused += 1
        files.append({
            "path": rel,
            **fingerprint,
            "title": p.stem,
            "category": classify(rel),
            "ext": p.suffix.lower(),
            "size_kb": round(st.st_size / 1024, 1),
            "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d"),
            "mtime_ts": int(st.st_mtime),
            "sha256": digest,
            "expires": infer_expiry(p.name),
            "status": (prev or {}).get("status", "pending") if unchanged else "pending",
            "parsed": bool((prev or {}).get("parsed", False)) if unchanged else False,
        })

    by_title: dict[str, list[str]] = {}
    by_hash: dict[str, list[str]] = {}
    for f in files:
        by_title.setdefault(f["title"], []).append(f["path"])
        if f.get("sha256"):
            by_hash.setdefault(f["sha256"], []).append(f["path"])
    conflicts = [{"title": t, "paths": ps} for t, ps in by_title.items() if len(ps) > 1]
    duplicates = [{"sha256": h, "paths": ps} for h, ps in by_hash.items() if len(ps) > 1]

    summary: dict[str, int] = {}
    for f in files:
        summary[f["category"]] = summary.get(f["category"], 0) + 1

    index = {
        "root": str(root),
        "scanned_at": datetime.now().isoformat(timespec="seconds"),
        "summary": {
            "total": len(files), "by_category": summary, "conflicts": len(conflicts),
            "duplicate_groups": len(duplicates), "reused_unchanged": reused,
        },
        "files": files,
        "conflicts": conflicts,
        "duplicates": duplicates,
        "skipped": skipped,
        "note": "只索引文件名/路径/指纹，未读取正文；本文件属私有数据，禁止提交仓库。",
    }

    out = Path(args.out) if args.out else root.parent / "enterprise_data_inventory.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"企业资料索引 -> {out}（{len(files)} 个文件，增量复用 {reused}，"
          f"同名冲突 {len(conflicts)}，重复组 {len(duplicates)}，跳过 {len(skipped)}）")
    print("分类：" + "，".join(f"{k} {v}" for k, v in sorted(summary.items(), key=lambda x: -x[1])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
