#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_format.py —— 响应格式解析器（机械结构抽取，产出"写作模版草稿"）。

输入：extract.py 导出的 JSON（投标文件格式/响应格式文件，可多个）。
输出：格式结构草稿 .json / .md —— 章节清单（含层级）、每章表格列头、槽位候选、章节定性，
     供后续"标书写作要求模版"的定稿（模型按 SKILL.md 在此基础上补 verbatim/规则/校验）。

章节识别规则（只认真章，不把条款号当章）：
  主章(level=1)：第X章 / 第X部分 / 一、二、三…十、
  子章(level=2)：（一）（二）…（十）
  条款号(1.1 / 3.5 / 4.2.4 等)一律不算章，仍归入所属章的正文 text。

用法：
  python analyze_format.py --in a.json [b.json ...] --out 格式结构
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# 主章：第X章/第X部分，或 一、二、…十、
MAIN_RE = re.compile(r"^\s*(?:第[一二三四五六七八九十百零]+[章节部分]|[一二三四五六七八九十]+、)")
# 子章：（一）（二）…（十）
SUB_RE = re.compile(r"^\s*[（(][一二三四五六七八九十]+[）)]")

# 落款/签章信号 -> fixed_form
FIXED_SIGNALS = ["盖单位章", "签字", "盖章", "公章", "承诺", "兹", "特此", "授权", "声明", "致：", "我公司", "我方"]
# 附件信号 -> attachment
ATTACH_SIGNALS = ["插入", "扫描件", "复印件", "截图", "附：", "证明材料", "粘贴", "提供"]
# 条件信号 -> conditional
COND_SIGNALS = ["如有", "如适用", "若", "可", "选一", "视情况", "（如有）"]


def chapter_level(text: str) -> int:
    """返回 1=主章、2=子章、0=非章节标题。"""
    t = text.strip()
    if MAIN_RE.match(t):
        return 1
    if SUB_RE.match(t):
        return 2
    return 0


def load(p: str) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def blocks_of(payloads):
    """拍平所有 docx blocks（保留顺序），返回 list[block]。"""
    out = []
    for pl in payloads:
        if pl.get("kind") == "docx":
            for b in pl.get("blocks", []):
                b = dict(b)
                b["_src"] = pl.get("file", "")
                out.append(b)
    return out


def classify(text: str) -> str:
    if any(s in text for s in ATTACH_SIGNALS) and "插入" in text:
        return "attachment"
    if any(s in text for s in FIXED_SIGNALS):
        return "fixed_form"
    if any(s in text for s in COND_SIGNALS):
        return "conditional"
    return "narrative"


def extract_slots(text: str) -> list[str]:
    slots = []
    for m in re.finditer(r"\{\{([^{}]+)\}\}", text):
        slots.append(m.group(1))
    for m in re.finditer(r"\{([^{}]{2,30})\}", text):  # {项目名称} 等单括号占位
        if not m.group(1).strip().startswith(("第", "一")):
            slots.append(m.group(1))
    for m in re.finditer(r"插入[《「]?([^《」》\s，。]{2,40})", text):
        slots.append("附:" + m.group(1))
    return list(dict.fromkeys(slots))


def analyze(payloads) -> dict:
    """单遍遍历：识别主/子章，段落与表格归入当前章；并剔除"目录"条目。

    目录判定：纯文本（无标题样式、无加粗）的章节行，且其前/后相邻非空段落也是章节行，
    即成组连续出现的章节标题列表（正文章节之间会有正文内容，不会连续成组）。
    """
    blocks = blocks_of(payloads)

    # 1) 标记目录条目
    toc_idx: set[int] = set()
    for i, b in enumerate(blocks):
        if b.get("kind") != "p":
            continue
        if chapter_level(b.get("text", "").strip()) == 0:
            continue
        if b.get("level") or b.get("bold"):
            continue  # 有标题样式或加粗 → 真章，不判目录
        prev_ok = i > 0 and blocks[i - 1].get("kind") == "p" and chapter_level(blocks[i - 1].get("text", "").strip()) > 0
        next_ok = i + 1 < len(blocks) and blocks[i + 1].get("kind") == "p" and chapter_level(blocks[i + 1].get("text", "").strip()) > 0
        if prev_ok or next_ok:
            toc_idx.add(i)

    # 2) 建章（跳过目录条目）
    chapters = []
    cur = None
    for i, b in enumerate(blocks):
        if b.get("kind") == "p":
            text = b.get("text", "").strip()
            lvl = chapter_level(text)
            if lvl and i not in toc_idx:
                cur = {"title": text, "level": lvl, "src": b.get("_src"),
                       "tables": [], "slots": [], "text": [], "type": "narrative"}
                chapters.append(cur)
            elif cur is not None:
                cur["text"].append(text)
                cur["slots"].extend(extract_slots(text))
        elif b.get("kind") == "tbl" and cur is not None:
            rows = b.get("rows", [])
            header = rows[0] if rows else []
            cur["tables"].append({"header": header, "rows": len(rows) - 1})
            for r in rows:
                cur["slots"].extend(extract_slots(" ".join(r)))

    # 3) 定性 + 槽位去重
    for c in chapters:
        full = " ".join(c["text"]) + " " + " ".join(h for t in c["tables"] for h in t["header"])
        c["type"] = classify(full)
        c["slots"] = list(dict.fromkeys(c["slots"]))
    return {"chapters": chapters,
            "统计": {"主章": sum(1 for c in chapters if c["level"] == 1),
                     "子章": sum(1 for c in chapters if c["level"] == 2),
                     "剔除目录": len(toc_idx)}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inputs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    payloads = [load(p) for p in args.inputs]
    result = analyze(payloads)

    Path(args.out + ".json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# 响应格式结构草稿", ""]
    for i, c in enumerate(result["chapters"], 1):
        prefix = "## " if c["level"] == 1 else "### "
        md.append(f"{prefix}{i}. {c['title']}  `{c['type']}`")
        if c.get("tables"):
            for t in c["tables"]:
                md.append(f"- 表格：{' | '.join(x for x in t['header'] if x)}（{t['rows']} 行）")
        if c.get("slots"):
            md.append(f"- 槽位：{'、'.join(c['slots'][:12])}")
        md.append("")
    Path(args.out + ".md").write_text("\n".join(md), encoding="utf-8")

    print(f"格式结构 -> {args.out}.json（主章 {result['统计']['主章']} 个，子章 {result['统计']['子章']} 个，剔除目录 {result['统计']['剔除目录']} 条）")


if __name__ == "__main__":
    main()
