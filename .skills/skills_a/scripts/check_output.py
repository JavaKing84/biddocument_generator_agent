#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_output.py —— 校验「标书写作要求模版」产出（json 必查，md 可选）。

用法：
    python check_output.py --json 标书写作要求模版.json
    python check_output.py --json 标书写作要求模版.json --md 标书写作要求模版.md

退出码：0 通过（可能有 warning）；1 有 error。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TYPES = {"fixed_form", "narrative", "attachment", "conditional"}
SOURCE_RE = re.compile(
    r"^(source|tender_doc|project_data|manual|derived|credit:.+)$"
)
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MD_SECTIONS = [f"## {i}." for i in range(10)]

errors: list[str] = []
warns: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warns.append(msg)


def check_json(data: dict) -> None:
    for key in ("template_id", "template_version", "generated_at", "source",
                "project", "chapter_types", "hard_rules", "veto_risks", "chapters", "pending"):
        if key not in data:
            err(f"缺少顶层字段：{key}")
    if errors:
        return

    src = data.get("source") or {}
    if not src.get("file"):
        err("source.file 为空")
    if not SHA_RE.match(str(src.get("sha256", ""))):
        err("source.sha256 不是 64 位小写十六进制")

    proj = data.get("project") or {}
    if not proj.get("name"):
        err("project.name 为空")

    hard = data.get("hard_rules") or []
    if len(hard) < 8:
        warn(f"hard_rules 仅 {len(hard)} 条（建议 ≥8）")

    if not data.get("veto_risks"):
        warn("veto_risks 为空：确认招标文件是否真的没有否决条款")

    chapters = data.get("chapters") or []
    if not chapters:
        err("chapters 为空")
        return
    cc = proj.get("chapter_count")
    uc = proj.get("unit_count")
    if cc:
        cc = int(cc)
        if uc:
            uc = int(uc)
            if uc != len(chapters):
                warn(f"project.unit_count={uc} 与 chapters 数 {len(chapters)} 不一致")
            if uc < cc:
                err(f"unit_count={uc} 小于 chapter_count={cc}：拆子表后单元数不应少于章数")
        elif cc != len(chapters):
            warn(f"project.chapter_count={cc} 与 chapters 数 {len(chapters)} 不一致；"
                 "若拆了子表请补 unit_count")

    ids: set[str] = set()
    tender_slots: list[str] = []

    for ch in chapters:
        cid = ch.get("id", "<无id>")
        if not ch.get("id"):
            err("章节缺少 id")
        elif cid in ids:
            err(f"{cid}: id 重复")
        else:
            ids.add(cid)

        if not ch.get("no"):
            err(f"{cid}: 缺少 no（原文编号）")
        if not ch.get("title"):
            err(f"{cid}: 缺少 title")

        ctype = ch.get("type")
        if ctype not in TYPES:
            err(f"{cid}: type={ctype} 不在四类内")
            continue

        required = ch.get("required")
        if required not in (True, False, "conditional"):
            err(f"{cid}: required={required} 非法")

        if ctype == "conditional" or required == "conditional":
            if not ch.get("condition"):
                err(f"{cid}: 条件章缺少 condition")

        if ctype == "narrative" and not ch.get("outline"):
            err(f"{cid}: narrative 章缺少 outline")
        if ctype == "attachment" and not ch.get("attachments"):
            err(f"{cid}: attachment 章缺少 attachments")
        if ctype == "fixed_form" and not (ch.get("fields") or ch.get("table") or ch.get("sub_items")):
            err(f"{cid}: fixed_form 章既无 fields 也无 table/sub_items")

        checks = ch.get("checks") or []
        if len(checks) < 2:
            warn(f"{cid}: checks 少于 2 条")

        for f in ch.get("fields") or []:
            key, s = f.get("key"), f.get("source")
            if not key:
                err(f"{cid}: 槽位缺少 key")
            if not s:
                err(f"{cid}.{key}: 槽位缺少 source")
            elif not SOURCE_RE.match(str(s)):
                err(f"{cid}.{key}: source={s} 不在枚举内")
            elif s == "tender_doc":
                tender_slots.append(f"{cid}.{key}")

        for ds in ch.get("data_source") or []:
            if not SOURCE_RE.match(str(ds)):
                err(f"{cid}: data_source={ds} 不在枚举内")

    pending_text = " ".join(map(str, data.get("pending") or []))
    if not pending_text.strip():
        err("pending 为空：缺口必须显性列出")
    for slot in tender_slots:
        key = slot.split(".", 1)[-1]
        if key not in pending_text:
            warn(f"{slot}: 依赖招标文件的槽位未在 pending 中出现（确认 §8 是否覆盖）")

    if data.get("abnormalities"):
        for a in data["abnormalities"]:
            if not a.get("type") or not a.get("detail"):
                err("abnormalities 条目缺少 type/detail")


def check_md(path: Path, data: dict) -> None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        err("md 缺少 YAML front matter")
    else:
        end = text.find("\n---", 3)
        front = text[3:end] if end > 0 else ""
        if not front.strip():
            err("md front matter 为空")
        for key in ("template_id", "template_version", "source_sha256"):
            if key not in front:
                err(f"md front matter 缺少 {key}")
        if data.get("template_id") and data["template_id"] not in front:
            err("md 与 json 的 template_id 不一致")
        if data.get("template_version") and data["template_version"] not in front:
            err("md 与 json 的 template_version 不一致")

    missing = [s for s in MD_SECTIONS if s not in text]
    if missing:
        err(f"md 缺少节标题：{missing}")

    for ch in data.get("chapters") or []:
        title = (ch.get("title") or "").replace(" ", "")
        if title and title not in text.replace(" ", ""):
            warn(f"md 中找不到章节标题「{ch.get('title')}」")

    if "【待招标文件确认】" not in text and any(
        f.get("source") == "tender_doc"
        for ch in data.get("chapters") or []
        for f in ch.get("fields") or []
    ):
        warn("存在 tender_doc 槽位但 md 未出现「【待招标文件确认】」占位")


def main() -> None:
    ap = argparse.ArgumentParser(description="校验标书写作要求模版")
    ap.add_argument("--json", required=True, help="模板 JSON 路径")
    ap.add_argument("--md", help="模板 Markdown 路径（可选）")
    args = ap.parse_args()

    jp = Path(args.json)
    if not jp.is_file():
        sys.exit(f"找不到文件：{jp}")
    data = json.loads(jp.read_text(encoding="utf-8"))
    check_json(data)
    if args.md:
        mp = Path(args.md)
        if not mp.is_file():
            err(f"找不到 md：{mp}")
        else:
            check_md(mp, data)

    for w in warns:
        print(f"[warn] {w}")
    for e in errors:
        print(f"[error] {e}")
    print(f"\n结果：{len(errors)} error / {len(warns)} warning")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
