#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scoring_matrix.py —— 评分矩阵构建与校验（纯标准库）。

把招标文件的评分办法变成可核对的结构化矩阵，回答三个问题：
  1) 一共有多少个评分点、分值合计是否等于总分；
  2) 每个评分点对应哪一章、有没有企业资料支撑；
  3) 哪些评分点还没有落章、没有证据。

输入（至少给一个）：
  --scoring  评分标准.json      结构化评分点（推荐；字段见下）
  --analysis 正文分析.json      analyze_body.py 的产出，脚本会尝试从评分办法文本中提取评分点
  --template 标书写作要求模版.json  用于把评分点映射到章节

评分标准.json 结构（数组或 {"items": [...]}）：
  [{
    "id": "SP-001",              # 可选，缺省自动编号
    "category": "技术",           # 技术/商务/价格/资格/服务
    "content": "评分内容",
    "points": 10,                # 分值（数字）
    "condition": "得分条件",
    "source_text": "招标原文",
    "evidence": {"file": "招标文件.docx", "page": 12, "section": "第三章"},
    "enterprise_evidence": [{"file": "资质/xx.pdf", "note": "ISO9001"}],
    "completeness": "full",       # full/partial/missing
    "strategy": "响应策略",
    "chapter": "ch05"            # 可选；缺省由脚本按关键词映射
  }]

输出：
  <out>.json  评分矩阵（含统计与校验结果）
  <out>.md    人读版矩阵

退出码：0 通过；1 分值合计不符或存在未落章评分点（可用 --allow-unmapped 放行）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

CN_NUM = "零一二三四五六七八九十"
POINT_RX = re.compile(r"(?:满分|分值|得分|共计|合计)?\s*[（(]?\s*(\d+(?:\.\d+)?)\s*分\s*[）)]?")
TOTAL_RX = re.compile(r"(?:总分|满分|合计)[^\d]{0,6}(\d+(?:\.\d+)?)\s*分")
SECTION_RX = re.compile(r"第[一二三四五六七八九十]+[章节部分]|[0-9]+(?:\.[0-9]+)*\s*[、.．]?\s*\S{2,20}")


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def normalize_items(data) -> list[dict]:
    if isinstance(data, dict):
        for key in ("items", "scoring", "评分标准", "评分项", "scores"):
            if key in data and isinstance(data[key], list):
                data = data[key]
                break
        else:
            data = [data]
    items = []
    for i, raw in enumerate(data, 1):
        if not isinstance(raw, dict):
            continue
        item = {
            "id": raw.get("id") or f"SP-{i:03d}",
            "category": raw.get("category") or raw.get("类别") or "未分类",
            "content": raw.get("content") or raw.get("评分内容") or raw.get("name") or "",
            "points": to_number(raw.get("points", raw.get("分值", raw.get("score")))),
            "condition": raw.get("condition") or raw.get("得分条件") or raw.get("criteria") or "",
            "source_text": raw.get("source_text") or raw.get("招标原文") or "",
            "evidence": raw.get("evidence") or {},
            "enterprise_evidence": raw.get("enterprise_evidence") or [],
            "completeness": raw.get("completeness") or "unknown",
            "strategy": raw.get("strategy") or "",
            "chapter": raw.get("chapter") or "",
            "status": raw.get("status") or "pending",
        }
        items.append(item)
    return items


def to_number(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.search(r"\d+(?:\.\d+)?", str(value))
    return float(m.group()) if m else None


def extract_from_analysis(analysis: dict) -> list[dict]:
    """从正文分析中尽力提取评分点：优先结构化字段，其次按行匹配“X分”。"""
    found = []
    # 1) 已有结构化评分字段
    for key in ("scoring", "scores", "评分办法", "评分标准"):
        value = analysis.get(key)
        if isinstance(value, list) and value:
            return normalize_items(value)
    # 2) 文本 / 表格行匹配
    texts: list[str] = []

    def walk(node):
        if isinstance(node, str):
            texts.append(node)
        elif isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            for x in node.values():
                walk(x)

    walk(analysis)
    seen = set()
    for line in texts:
        for seg in re.split(r"[\n\r]+", line):
            seg = seg.strip()
            if not seg or seg in seen:
                continue
            m = POINT_RX.search(seg)
            if not m:
                continue
            points = float(m.group(1))
            if points <= 0 or points > 100:
                continue
            if len(seg) < 6 or len(seg) > 300:
                continue
            seen.add(seg)
            found.append({
                "id": f"SP-{len(found) + 1:03d}",
                "category": guess_category(seg),
                "content": re.sub(r"\s+", " ", seg)[:200],
                "points": points,
                "condition": "",
                "source_text": seg[:300],
                "evidence": {},
                "enterprise_evidence": [],
                "completeness": "unknown",
                "strategy": "",
                "chapter": "",
                "status": "pending",
            })
    return found


def guess_category(text: str) -> str:
    rules = [
        ("价格", ("报价", "价格分", "评标价", "低价")),
        ("技术", ("技术", "方案", "参数", "工艺", "性能", "实施")),
        ("商务", ("商务", "业绩", "资质", "财务", "信誉", "证书")),
        ("服务", ("服务", "售后", "培训", "响应", "运维")),
        ("资格", ("资格", "准入", "营业执照")),
    ]
    for name, keys in rules:
        if any(k in text for k in keys):
            return name
    return "未分类"


def detect_total(analysis: dict | None, items: list[dict]) -> float | None:
    if analysis:
        texts = []

        def walk(node):
            if isinstance(node, str):
                texts.append(node)
            elif isinstance(node, list):
                for x in node:
                    walk(x)
            elif isinstance(node, dict):
                for x in node.values():
                    walk(x)

        walk(analysis)
        for text in texts:
            m = TOTAL_RX.search(text)
            if m:
                return float(m.group(1))
    return None


def chapter_index(template: dict) -> list[dict]:
    chapters = template.get("chapters") or []
    result = []
    for c in chapters:
        if not isinstance(c, dict):
            continue
        checks = c.get("checks") or []
        labels = [f.get("label", "") for f in (c.get("fields") or []) if isinstance(f, dict)]
        result.append({
            "id": c.get("id") or "",
            "no": c.get("no") or "",
            "title": c.get("title") or "",
            "type": c.get("type") or "",
            "text": " ".join([c.get("title", "")] + list(checks) + labels),
        })
    return result


def bigrams(text: str) -> set[str]:
    text = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", text)
    return {text[i:i + 2] for i in range(max(0, len(text) - 1))}


CATEGORY_CHAPTER_KEYS = {
    "价格": ("投标函", "报价", "开标", "价格"),
    "商务": ("商务", "资格", "业绩", "资信", "响应"),
    "技术": ("技术", "方案", "实施", "工艺"),
    "服务": ("服务", "售后", "培训", "运维"),
    "资格": ("资格", "商务", "证明"),
}


def map_chapter(item: dict, chapters: list[dict]) -> tuple[str, float]:
    if item.get("chapter"):
        return item["chapter"], 1.0
    # 1) 按评分类别命中章节标题（确定性优先）
    for key in CATEGORY_CHAPTER_KEYS.get(item.get("category", ""), ()):
        for c in chapters:
            if c["type"] != "attachment" and key in c["title"]:
                return c["id"], 1.0
    # 2) 关键词重合度兜底
    src = " ".join([item.get("content", ""), item.get("condition", ""), item.get("category", "")])
    src_bg = bigrams(src)
    best, best_score = "", 0.0
    for c in chapters:
        if c["type"] == "attachment":
            continue
        score = len(src_bg & bigrams(c["text"])) / max(1, len(src_bg))
        if score > best_score:
            best, best_score = c["id"], score
    return (best, best_score) if best_score >= 0.05 else ("", best_score)


def build_matrix(items: list[dict], template: dict | None, total: float | None) -> dict:
    chapters = chapter_index(template) if template else []
    unmapped = []
    for item in items:
        chapter, score = map_chapter(item, chapters) if chapters else (item.get("chapter", ""), 0.0)
        item["chapter"] = chapter
        item["match_score"] = round(score, 3)
        if not chapter:
            unmapped.append(item["id"])

    scored = [i for i in items if i.get("points") is not None]
    sum_points = round(sum(i["points"] for i in scored), 2)
    by_cat: dict[str, float] = {}
    for i in scored:
        by_cat[i["category"]] = round(by_cat.get(i["category"], 0.0) + i["points"], 2)

    problems = []
    warnings = []
    if total is not None and abs(sum_points - total) > 0.01:
        problems.append(f"评分点分值合计 {sum_points} 与招标总分 {total} 不符，差 {round(sum_points - total, 2)}")
    no_points = [i["id"] for i in items if i.get("points") is None]
    if no_points:
        warnings.append(f"{len(no_points)} 个评分点没有解析出分值：{', '.join(no_points[:8])}")
    if unmapped:
        warnings.append(f"{len(unmapped)} 个评分点未映射到章节：{', '.join(unmapped[:8])}")
    no_evidence = [i["id"] for i in items if not i.get("evidence")]
    if no_evidence:
        warnings.append(f"{len(no_evidence)} 个评分点缺少招标原文证据：{', '.join(no_evidence[:8])}")
    missing = [i["id"] for i in items if i.get("completeness") == "missing"]
    if missing:
        warnings.append(f"{len(missing)} 个评分点企业资料缺失：{', '.join(missing[:8])}")

    mapped = len(items) - len(unmapped)
    return {
        "summary": {
            "item_count": len(items),
            "scored_count": len(scored),
            "sum_points": sum_points,
            "declared_total": total,
            "points_by_category": by_cat,
            "mapped_count": mapped,
            "coverage": round(mapped / len(items), 3) if items else 0.0,
            "unmapped": unmapped,
        },
        "problems": problems,
        "warnings": warnings,
        "items": items,
    }


def render_md(matrix: dict) -> str:
    s = matrix["summary"]
    lines = [
        "# 评分矩阵",
        "",
        f"- 评分点：{s['item_count']} 个（有分值 {s['scored_count']} 个）",
        f"- 分值合计：{s['sum_points']}（招标总分：{s['declared_total'] if s['declared_total'] is not None else '未识别'}）",
        f"- 分类分值：" + "，".join(f"{k} {v}" for k, v in s["points_by_category"].items()),
        f"- 章节覆盖：{s['mapped_count']}/{s['item_count']}（覆盖度 {s['coverage']}）",
        "",
    ]
    if matrix["problems"]:
        lines += ["## 阻断问题", ""] + [f"- {p}" for p in matrix["problems"]] + [""]
    if matrix["warnings"]:
        lines += ["## 提示", ""] + [f"- {w}" for w in matrix["warnings"]] + [""]
    lines += [
        "## 矩阵明细",
        "",
        "| 编号 | 分类 | 分值 | 评分内容 | 章节 | 企业资料 | 完整度 | 策略 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i in matrix["items"]:
        content = str(i.get("content", "")).replace("|", "／")[:60]
        strategy = str(i.get("strategy", "")).replace("|", "／")[:40]
        ev = "有" if i.get("enterprise_evidence") else "无"
        lines.append(
            f"| {i['id']} | {i['category']} | {i.get('points', '')} | {content} | "
            f"{i.get('chapter') or '『未落章』'} | {ev} | {i.get('completeness', '')} | {strategy} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="评分矩阵构建与校验")
    ap.add_argument("--scoring", help="结构化评分标准 JSON")
    ap.add_argument("--analysis", help="正文分析 JSON（analyze_body.py 产出）")
    ap.add_argument("--template", help="标书写作要求模版 JSON（用于章节映射）")
    ap.add_argument("--total", type=float, help="招标总分（缺省尝试自动识别）")
    ap.add_argument("--out", required=True, help="输出前缀，生成 <out>.json / <out>.md")
    ap.add_argument("--allow-unmapped", action="store_true", help="存在未落章评分点时不阻断")
    args = ap.parse_args()

    analysis = load_json(args.analysis) if args.analysis else None
    if args.scoring:
        items = normalize_items(load_json(args.scoring))
    elif analysis is not None:
        items = extract_from_analysis(analysis)
    else:
        print("需要 --scoring 或 --analysis 至少一个输入", file=sys.stderr)
        return 2

    template = load_json(args.template) if args.template else None
    total = args.total if args.total is not None else detect_total(analysis, items)
    matrix = build_matrix(items, template, total)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(matrix, ensure_ascii=False, indent=2), encoding="utf-8")
    out.with_suffix(".md").write_text(render_md(matrix), encoding="utf-8")

    print(f"评分点 {matrix['summary']['item_count']} 个，合计 {matrix['summary']['sum_points']} 分，"
          f"覆盖度 {matrix['summary']['coverage']}")
    for p in matrix["problems"]:
        print("阻断：" + p, file=sys.stderr)
    for w in matrix["warnings"]:
        print("提示：" + w, file=sys.stderr)

    exit_code = 0
    if matrix["problems"]:
        exit_code = 1
    if matrix["summary"]["unmapped"] and not args.allow_unmapped:
        exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
