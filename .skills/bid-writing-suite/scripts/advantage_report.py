#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""advantage_report.py —— 企业竞争优势分析（纯标准库，确定性输出）。

目标：只从企业真实资料里找"能得分、能写进标书"的优势，并说清证据在哪；
      找不到证据的维度明确标【待补】，绝不虚构业绩、资质、参数、金额、人员。

输入：
  --facts    企业事实 JSON（结构见 examples/enterprise_facts.example.json）或企业数据目录
  --scoring  评分矩阵 JSON（scoring_matrix.py 产出，可选；用于把优势对齐到评分点）
  --profile  可选，企业资料索引 JSON（结构：{"files":[{"path","category","title"}]}）
  --out      输出前缀，生成 <out>.json / <out>.md

输出：
  advantages[]：{id, dimension, statement, evidence[], scoring_items[], strength, gap}
  gaps[]：有评分点但企业资料缺失的维度
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# 维度 → 关键字段名（在 facts 里出现即视为有该类优势线索）
DIMENSIONS = {
    "资质": ("qualifications", "qualification_summary", "certificates", "资质"),
    "业绩": ("projects", "cases", "similar_projects", "业绩"),
    "人员": ("personnel", "team", "staff", "人员", "团队"),
    "技术": ("patents", "technology", "rd", "技术", "专利"),
    "财务": ("finance", "financial", "revenue", "财务"),
    "服务": ("service", "after_sales", "服务", "售后"),
    "信誉": ("honors", "awards", "credit", "荣誉", "信用"),
}

DIM_TO_SCORING = {
    "资质": ("资质", "证书", "认证", "资格"),
    "业绩": ("业绩", "案例", "合同", "项目经验"),
    "人员": ("人员", "团队", "项目经理", "职称"),
    "技术": ("技术", "方案", "专利", "研发"),
    "财务": ("财务", "营收", "注册资金", "资产"),
    "服务": ("服务", "售后", "响应", "培训"),
    "信誉": ("信誉", "荣誉", "奖项", "信用"),
}


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_facts(path: str) -> dict:
    p = Path(path)
    if p.is_file():
        data = load_json(p)
        return data if isinstance(data, dict) else {}
    facts = {}
    if p.is_dir():
        for name in ("enterprise_facts.json", "work/enterprise_facts.json"):
            data = load_json(p / name)
            if isinstance(data, dict):
                facts.update(data)
    return facts


def flatten(node, prefix="") -> list[tuple[str, str]]:
    """把任意嵌套结构压平成 (路径, 值) 列表，只保留标量叶子。"""
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            out.extend(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            out.extend(flatten(v, f"{prefix}[{i}]"))
    elif isinstance(node, (str, int, float)) and str(node).strip():
        out.append((prefix, str(node)))
    return out


def find_dimension_values(facts: dict) -> dict[str, list[tuple[str, str]]]:
    leaves = flatten(facts)
    result = {dim: [] for dim in DIMENSIONS}
    for path, value in leaves:
        low = path.lower()
        for dim, keys in DIMENSIONS.items():
            if any(k.lower() in low for k in keys):
                result[dim].append((path, value))
                break
    return result


def match_scoring(dim: str, scoring_items: list[dict]) -> list[dict]:
    keywords = DIM_TO_SCORING.get(dim, ())
    hits = []
    for item in scoring_items:
        text = " ".join([str(item.get("content", "")), str(item.get("condition", "")),
                         str(item.get("category", ""))])
        if any(k in text for k in keywords):
            hits.append({"id": item.get("id"), "points": item.get("points"),
                         "content": str(item.get("content", ""))[:60],
                         "chapter": item.get("chapter", ""), "category": item.get("category", "")})
    return hits


def load_profile(path: str) -> list[dict]:
    """读取企业资料索引（enterprise_index.py 产出），把文件条目转成优势证据。"""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return []
    files = data.get("files", []) if isinstance(data, dict) else []
    out = []
    for f in files:
        if not isinstance(f, dict) or not f.get("path"):
            continue
        out.append({"path": f"files[{f.get('category', '未分类')}]", "value": f.get("title") or Path(f["path"]).name})
    return out


def build(facts: dict, scoring_items: list[dict], profile: list[tuple[str, str]] | None = None) -> dict:
    dim_values = find_dimension_values(facts)
    if profile:
        # 文件索引按 category 归入维度（category 名与 DIMENSIONS 的键对齐）
        for path, value in profile:
            cat = path.split("[")[1].split("]")[0] if "[" in path else ""
            if cat in dim_values and value not in [v for _, v in dim_values[cat]]:
                dim_values[cat].append((path, value))
    advantages, gaps = [], []
    idx = 0
    for dim, values in dim_values.items():
        hits = match_scoring(dim, scoring_items)
        if values:
            idx += 1
            evidence = [{"source": path, "value": value} for path, value in values[:6]]
            strength = "strong" if len(values) >= 3 else "medium"
            advantages.append({
                "id": f"ADV-{idx:03d}",
                "dimension": dim,
                "statement": template_statement(dim, values),
                "evidence": evidence,
                "scoring_items": hits,
                "strength": strength,
                "gap": "" if hits else "该维度有资料，但未匹配到评分点，可写入一般性优势段落",
            })
        elif hits:
            gaps.append({
                "dimension": dim,
                "reason": "招标有该维度评分点，但企业资料中未找到对应内容",
                "scoring_items": hits,
                "action": "【待补】向企业索取该维度的证明材料；补齐前不得在标书中作任何承诺",
            })
    return {
        "summary": {
            "advantage_count": len(advantages),
            "gap_count": len(gaps),
            "dimensions_with_data": [a["dimension"] for a in advantages],
        },
        "advantages": advantages,
        "gaps": gaps,
    }


DIM_PHRASE = {
    "资质": "已取得并保持有效的资质与认证",
    "业绩": "具备可核验的同类项目业绩",
    "人员": "配备可核验的专职人员与执业资格",
    "技术": "拥有可核验的技术积累（专利/检测/研发）",
    "财务": "具备可核验的财务与信用实力",
    "服务": "具备可落地的服务与售后保障",
    "信誉": "拥有可核验的信誉与荣誉记录",
}


def template_statement(dim: str, values: list[tuple[str, str]]) -> str:
    """用值的"名称类"字段成句，并显式给出条数与"可核对"指向，避免空泛形容。"""
    names = []
    for path, value in values:
        tail = path.split(".")[-1].split("[")[0].lower()
        if tail in ("name", "title", "summary", "name_cn", "项目名称", "证书名称"):
            names.append(value)
    if not names:
        names = [v for _, v in values[:2]]
    sample = "、".join(names[:4])
    more = f"等 {len(names)} 项" if len(names) > 4 else ""
    return (f"我公司{DIM_PHRASE.get(dim, f'在{dim}方面')}：{sample}{more}。"
            f"以上信息均可通过随附证明材料逐项核对。")


def render_md(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# 企业竞争优势分析",
        "",
        f"- 可用优势维度：{s['advantage_count']} 个（{'、'.join(s['dimensions_with_data']) or '无'}）",
        f"- 资料缺口维度：{s['gap_count']} 个",
        "",
        "## 一、可用优势（只能引用真实资料）",
        "",
    ]
    if not report["advantages"]:
        lines.append("暂无。企业资料中未识别到可用的竞争优势线索。")
    for a in report["advantages"]:
        lines += [
            f"### {a['id']} · {a['dimension']}（强度：{a['strength']}）",
            "",
            f"- 表述：{a['statement']}",
            f"- 证据来源：" + "；".join(f"`{e['source']}` = {e['value'][:40]}" for e in a["evidence"]),
        ]
        if a["scoring_items"]:
            lines.append("- 对应评分点：" + "；".join(
                f"{i['id']}（{i['points']}分，{i['content']}）" for i in a["scoring_items"]))
        if a["gap"]:
            lines.append(f"- 提示：{a['gap']}")
        lines.append("")

    lines += ["## 二、资料缺口（禁止编造，按此清单补件）", ""]
    if not report["gaps"]:
        lines.append("无。")
    for g in report["gaps"]:
        lines.append(f"- {g['dimension']}：{g['reason']}；涉及评分点 "
                     + "、".join(f"{i['id']}（{i['points']}分）" for i in g["scoring_items"])
                     + f"。动作：{g['action']}")

    lines += [
        "",
        "## 三、使用规则",
        "",
        "1. 只有证据来源指向企业真实文件的表述可以写入标书；",
        "2. 缺口维度一律写【待补：…】，不得用行业通用说法替代企业事实；",
        "3. 同一优势在多个评分点复用时，表述要一致，不重复堆砌。",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="企业竞争优势分析")
    ap.add_argument("--facts", required=True, help="企业事实 JSON 或企业数据目录")
    ap.add_argument("--scoring", help="评分矩阵 JSON（可选）")
    ap.add_argument("--profile", help="企业资料索引 JSON（enterprise_index.py 产出，可选）")
    ap.add_argument("--out", required=True, help="输出前缀")
    args = ap.parse_args()

    facts = load_facts(args.facts)
    scoring_items = []
    if args.scoring:
        data = load_json(Path(args.scoring))
        if isinstance(data, dict):
            scoring_items = data.get("items", [])
        elif isinstance(data, list):
            scoring_items = data

    profile = load_profile(args.profile) if args.profile else None
    report = build(facts, scoring_items, profile)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    out.with_suffix(".md").write_text(render_md(report), encoding="utf-8")
    print(f"优势 {report['summary']['advantage_count']} 项，缺口 {report['summary']['gap_count']} 项")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
