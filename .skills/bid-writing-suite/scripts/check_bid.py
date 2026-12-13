#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_bid.py —— 投标标书生成后自检（项目无关，纯标准库）。

不硬编码任何具体项目的章节/措辞，改为：
  1) 各章无残留 {{槽位}}
  2) 必交章节产出齐全、条件章正确（按模版 required + 项目数据布尔量，读 00_生成清单.md 核对）
  3) fixed_form 章关键原文未被改写（取 verbatim 里最长的非槽位片段抽查）
  4) 待补/待确认项汇总
  5) 评分矩阵覆盖（可选 --scoring）
  6) 废标项分类与风险等级（可选 --veto，输出 invalid_bid / rejection_item 与 risk_level）

用法：
  python check_bid.py --template 标书写作要求模版.json --project 项目数据.json --out <生成目录>
  python check_bid.py ... --scoring 评分矩阵.json --veto 废标条款.json --report 检查报告.json
退出码：0 通过（可能有 warning）；1 有 error。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from generate_from_template import post_process  # 复用生成侧的二选一等章级规则

errors: list[str] = []
warns: list[str] = []


def err(m): errors.append(m)
def warn(m): warns.append(m)


def truthy(v) -> bool:
    return v in (True, "true", "是", "1", 1, "yes")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scoring", help="评分矩阵 JSON（scoring_matrix.py 产出）")
    ap.add_argument("--veto", help="废标条款 JSON：{items:[{id,type,content,severity,keywords}]}")
    ap.add_argument("--report", help="输出检查报告 JSON 路径")
    args = ap.parse_args()

    tpl = json.loads(Path(args.template).read_text(encoding="utf-8"))
    project = json.loads(Path(args.project).read_text(encoding="utf-8"))
    out = Path(args.out)

    chapters = tpl.get("chapters", [])
    by_id = {c["id"]: c for c in chapters}

    # 读生成清单，建立 id -> 文件名 与 跳过集合
    manifest = (out / "00_生成清单.md").read_text(encoding="utf-8") if (out / "00_生成清单.md").exists() else ""
    produced_map = {}
    for m in re.finditer(r"-\s+(\S+)\s+->\s+(\S+\.md)", manifest):
        produced_map[m.group(1)] = m.group(2)
    skipped = set(re.findall(r"-\s+(\S+)\s*（[^）]*）", manifest))
    # 兼容无括号的跳过行
    if not skipped:
        for m in re.finditer(r"## 跳过章节[\s\S]*?(?:\n## |\Z)", manifest):
            skipped |= set(re.findall(r"-\s+(\S+)", m.group(0)))

    # 1) 残留槽位
    for f in sorted(out.rglob("*.md")):
        text = f.read_text(encoding="utf-8")
        for m in re.finditer(r"\{\{\s*([^{}]+?)\s*\}\}", text):
            err(f"{f.name}: 残留槽位 {{ {m.group(1)} }}")

    # 2) 必交/条件章（与 generate_bid.py 的跳过逻辑保持一致）
    has_agent = truthy(project.get("是否委托代理人"))
    has_jv = truthy(project.get("是否联合体投标"))
    has_agency = truthy(project.get("是否代理商投标"))
    skip_ids: set[str] = set()
    skip_ids.add("ch02b" if not has_agent else "ch02a")
    if not has_jv:
        skip_ids.add("ch03")
    if not has_agency:
        skip_ids.add("ch07f")
    for ch in chapters:
        if ch.get("required") is False:
            skip_ids.add(ch["id"])
        if ch.get("condition_key"):
            want = ch.get("condition_value", True)
            if truthy(project.get(ch["condition_key"])) != (want is True):
                skip_ids.add(ch["id"])
    for ch in chapters:
        cid = ch["id"]
        produced = cid in produced_map
        should_produce = cid not in skip_ids
        if should_produce and not produced:
            err(f"{cid}（{ch.get('title')}）：应产出但缺失")
        if not should_produce and produced:
            err(f"{cid}（{ch.get('title')}）：不应产出却存在")

    # 3) fixed_form 关键原文抽查
    for ch in chapters:
        if ch.get("type") != "fixed_form" or not ch.get("verbatim"):
            continue
        fname = produced_map.get(ch["id"])
        if not fname or not (out / fname).exists():
            continue
        text = (out / fname).read_text(encoding="utf-8")
        # 先套用生成侧的章级规则（二选一删改），再取非槽位片段抽查前 3 个最长者
        verbatim = ch["verbatim"]
        try:
            verbatim = post_process(ch["id"], verbatim, project)
        except Exception:
            pass
        frags = [s.strip() for s in re.split(r"\{\{[^{}]*\}\}", verbatim) if len(s.strip()) >= 12]
        frags = sorted(set(frags), key=len, reverse=True)[:3]
        for frag in frags:
            if frag not in text:
                err(f"{fname}: 固定原文片段被改写/缺失：{frag[:20]}…")

    # 4) 金额/税率/交货期 一致性（尽力而为，仅 warn）
    amount_pat = re.compile(r"报价[^\d]{0,4}([\d,]+(?:\.\d+)?)")
    amounts = set()
    for f in out.rglob("*.md"):
        amounts.update(amount_pat.findall(f.read_text(encoding="utf-8")))
    if len(amounts) > 1:
        warn(f"发现多个报价数值 {sorted(amounts)}，请人工确认三处金额一致")

    pend = sorted(set(re.findall(r"【待补：[^】]+】|【待招标文件确认】|【待定】", "".join(f.read_text(encoding="utf-8") for f in out.rglob("*.md")))))
    all_text = "".join(f.read_text(encoding="utf-8") for f in out.rglob("*.md"))

    scoring_result = None
    if args.scoring:
        scoring = json.loads(Path(args.scoring).read_text(encoding="utf-8"))
        items = scoring.get("items", [])
        unmapped = [i["id"] for i in items if not i.get("chapter")]
        missing = [i["id"] for i in items if i.get("completeness") == "missing"]
        unknown = [i["id"] for i in items if i.get("completeness") in (None, "unknown")]
        if unmapped:
            err(f"评分点未落章：{', '.join(unmapped[:10])}")
        if missing:
            warn(f"评分点企业资料缺失：{', '.join(missing[:10])}")
        if unknown:
            warn(f"评分点资料完整度未确认：{len(unknown)} 个")
        scoring_result = {
            "item_count": len(items),
            "unmapped": unmapped,
            "missing": missing,
            "unknown": unknown,
            "coverage": scoring.get("summary", {}).get("coverage"),
            "sum_points": scoring.get("summary", {}).get("sum_points"),
        }

    veto_result = None
    if args.veto:
        veto = json.loads(Path(args.veto).read_text(encoding="utf-8"))
        items = veto.get("items", veto if isinstance(veto, list) else [])
        checked = []
        for i, item in enumerate(items, 1):
            keywords = item.get("keywords") or []
            hit = [k for k in keywords if k in all_text] if keywords else []
            responded = bool(keywords) and len(hit) == len(keywords)
            severity = item.get("severity") or ("critical" if item.get("type") == "invalidBid" else "warning")
            checked.append({
                "id": item.get("id") or f"VETO-{i:03d}",
                "type": item.get("type") or "rejectionItem",
                "content": item.get("content", ""),
                "severity": severity,
                "responded": responded,
                "hit_keywords": hit,
                "note": "" if responded else ("需人工确认响应位置" if not keywords else "未在生成文件中找到响应关键词"),
            })
        high = [c for c in checked if not c["responded"] and c["severity"] == "critical"]
        medium = [c for c in checked if not c["responded"] and c["severity"] != "critical"]
        risk_level = "high" if high else ("medium" if medium else "low")
        if high:
            err(f"高风险废标项未响应：{', '.join(c['id'] for c in high)}")
        elif medium:
            warn(f"存在未响应废标项：{', '.join(c['id'] for c in medium)}")
        veto_result = {
            "total": len(checked),
            "invalid_bid": sum(1 for c in checked if c["type"] == "invalidBid"),
            "rejection_item": sum(1 for c in checked if c["type"] != "invalidBid"),
            "unresponded": [c["id"] for c in checked if not c["responded"]],
            "risk_level": risk_level,
            "items": checked,
        }

    if len(amounts) > 1:
        warn(f"发现多个报价数值 {sorted(amounts)}，请人工确认三处金额一致")

    if pend:
        print("待补/待确认项：")
        for p in pend:
            print(f"  - {p}")

    for w in warns:
        print(f"[warn] {w}")
    for e in errors:
        print(f"[error] {e}")
    print(f"\n结果：{len(errors)} error / {len(warns)} warning")
    if scoring_result:
        print(f"评分覆盖：{scoring_result['coverage']}（未落章 {len(scoring_result['unmapped'])}）")
    if veto_result:
        print(f"废标风险：{veto_result['risk_level']}（未响应 {len(veto_result['unresponded'])} 项）")

    if args.report:
        report = {
            "errors": errors,
            "warnings": warns,
            "pending": pend,
            "scoring": scoring_result,
            "veto": veto_result,
        }
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
