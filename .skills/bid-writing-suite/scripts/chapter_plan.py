#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""chapter_plan.py —— 把「评分矩阵 + 写作模版 + 竞争优势」合成逐章任务卡。

解决的问题：此前评分矩阵只产出给人看的报告，生成脚本不消费它，导致
"评分点全覆盖"靠人看报告保证。本脚本把评分点按章节聚合，输出生成阶段
可直接读取的 `章节任务卡.json`，并由 generate_from_template.py `--plan` 消费。

输入（至少 --scoring + --template）：
  --scoring    评分矩阵.json（scoring_matrix.py 产出）
  --template   标书写作要求模版.json（章节 id/标题/类型）
  --advantage  竞争优势.json（advantage_report.py 产出，可选）
输出：
  --out        前缀 → <out>.json / <out>.md
退出码：0 正常；2 输入缺失。

任务卡结构：
  chapters[]: {id,no,title,type,bundle,total_points,scoring_items[],advantages[],gaps[]}
  summary: {chapter_count,chapters_with_scores,points_total,points_mapped,unmapped,missing_evidence}
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def load_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def bundle_of(ch: dict) -> str:
    if ch.get("bundle") in ("商务", "技术"):
        return ch["bundle"]
    full = f"{ch.get('no', '')}{ch.get('title', '')}"
    if any(k in full for k in ("技术", "性能", "参数", "检测", "报告", "施工", "供货",
                               "配置", "质保", "服务", "材料", "产品")):
        return "技术"
    return "商务"


def build(scoring: dict, template: dict, advantage: dict | None) -> dict:
    items = scoring.get("items", []) if isinstance(scoring, dict) else list(scoring or [])
    chapters = [c for c in (template.get("chapters") or []) if isinstance(c, dict) and c.get("id")]

    by_chapter: dict[str, list[dict]] = {}
    unmapped = []
    for item in items:
        cid = item.get("chapter") or ""
        if not cid:
            unmapped.append(item.get("id"))
            continue
        by_chapter.setdefault(cid, []).append(item)

    adv_by_chapter: dict[str, list[dict]] = {}
    gaps_by_chapter: dict[str, list[dict]] = {}
    if advantage:
        for adv in advantage.get("advantages", []):
            for sp in adv.get("scoring_items", []):
                cid = sp.get("chapter") or ""
                if cid:
                    adv_by_chapter.setdefault(cid, []).append({
                        "dimension": adv.get("dimension"),
                        "statement": adv.get("statement"),
                        "strength": adv.get("strength"),
                        "sp_id": sp.get("id"),
                    })
        for gap in advantage.get("gaps", []):
            for sp in gap.get("scoring_items", []):
                cid = sp.get("chapter") or ""
                if cid:
                    gaps_by_chapter.setdefault(cid, []).append({
                        "dimension": gap.get("dimension"),
                        "reason": gap.get("reason"),
                        "action": gap.get("action"),
                        "sp_id": sp.get("id"),
                    })

    out_chapters = []
    points_total = 0.0
    points_mapped = 0.0
    missing_evidence = []
    for ch in chapters:
        cid = ch["id"]
        ch_items = by_chapter.get(cid, [])
        pts = round(sum(float(i.get("points") or 0) for i in ch_items), 2)
        points_total += pts
        if ch_items:
            points_mapped += pts
        for i in ch_items:
            if not i.get("evidence"):
                missing_evidence.append(i.get("id"))
        out_chapters.append({
            "id": cid,
            "no": ch.get("no", ""),
            "title": ch.get("title", ""),
            "type": ch.get("type", ""),
            "bundle": bundle_of(ch),
            "total_points": pts,
            "scoring_items": [{
                "id": i.get("id"),
                "category": i.get("category"),
                "points": i.get("points"),
                "content": i.get("content"),
                "condition": i.get("condition"),
                "source_text": i.get("source_text"),
                "evidence": i.get("evidence") or {},
                "enterprise_evidence": i.get("enterprise_evidence") or [],
                "evidence_status": i.get("evidence_status"),
                "evidence_review_note": i.get("evidence_review_note"),
                "completeness": i.get("completeness"),
                "strategy": i.get("strategy"),
            } for i in ch_items],
            "advantages": adv_by_chapter.get(cid, []),
            "gaps": gaps_by_chapter.get(cid, []),
        })

    by_status: dict[str, int] = {}
    for i in items:
        st = i.get("evidence_status")
        if st:
            by_status[st] = by_status.get(st, 0) + 1

    return {
        "summary": {
            "chapter_count": len(out_chapters),
            "chapters_with_scores": sum(1 for c in out_chapters if c["scoring_items"]),
            "scoring_item_count": len(items),
            "points_total": round(points_total, 2),
            "points_mapped": round(points_mapped, 2),
            "unmapped_items": unmapped,
            "missing_evidence_items": missing_evidence,
            "evidence_by_status": by_status,
        },
        "chapters": out_chapters,
    }


def render_md(plan: dict) -> str:
    s = plan["summary"]
    lines = [
        "# 章节任务卡（评分点 → 章节）",
        "",
        f"- 章节：{s['chapter_count']} 个，其中 {s['chapters_with_scores']} 个承载评分点",
        f"- 评分点：{s['scoring_item_count']} 个，分值 {s['points_mapped']} / {s['points_total']}",
        f"- 未落章评分点：{len(s['unmapped_items'])} 个"
        + (f"（{', '.join(s['unmapped_items'][:8])}）" if s["unmapped_items"] else ""),
        f"- 缺招标原文证据的评分点：{len(s['missing_evidence_items'])} 个",
        "",
        "## 逐章任务",
        "",
    ]
    for ch in plan["chapters"]:
        if not ch["scoring_items"] and not ch["advantages"]:
            continue
        lines.append(f"### {ch['id']} · {ch['no']}{ch['title']}（{ch['bundle']}标 / {ch['type']} / {ch['total_points']} 分）")
        lines.append("")
        for i in ch["scoring_items"]:
            ev = i.get("evidence") or {}
            ev_txt = f"（{ev.get('file', '')} 第{ev.get('page')}页）" if ev else "（缺原文页码）"
            lines.append(f"- **{i['id']}** {i.get('points')} 分｜{i.get('content')}{ev_txt}")
            if i.get("condition"):
                lines.append(f"  - 得分条件：{i['condition']}")
            if i.get("evidence_status"):
                lines.append(f"  - 企业证据状态：{i['evidence_status']}")
            if i.get("evidence_review_note"):
                lines.append(f"  - 核验提示：{i['evidence_review_note']}")
            if i.get("strategy"):
                lines.append(f"  - 策略：{i['strategy']}")
        for a in ch["advantages"]:
            lines.append(f"- 优势线索（{a['dimension']}）：{a['statement']}")
        for g in ch["gaps"]:
            lines.append(f"- 【待补】{g['dimension']}：{g['reason']} → {g['action']}")
        lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="评分矩阵 → 逐章任务卡")
    ap.add_argument("--scoring", required=True, help="评分矩阵.json")
    ap.add_argument("--template", required=True, help="标书写作要求模版.json")
    ap.add_argument("--advantage", help="竞争优势.json（可选）")
    ap.add_argument("--out", required=True, help="输出前缀")
    args = ap.parse_args()

    scoring = load_json(args.scoring)
    template = load_json(args.template)
    advantage = load_json(args.advantage) if args.advantage else None

    plan = build(scoring, template, advantage)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    out.with_suffix(".md").write_text(render_md(plan), encoding="utf-8")

    s = plan["summary"]
    print(f"章节任务卡 -> {out.with_suffix('.json')}（{s['chapter_count']} 章，"
          f"{s['chapters_with_scores']} 章有评分点，未落章 {len(s['unmapped_items'])}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
