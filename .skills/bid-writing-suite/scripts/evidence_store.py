#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evidence_store.py —— 证据状态与评分点匹配（企业资料 → 评分点）。

定位：不建数据库，只把「企业资料索引 + 评分矩阵」做确定性关联，回答三件事：
  1) 这个评分点，企业有没有对应材料？
  2) 有材料时，证据状态是 已核验 / 待核验 / 过期 / 冲突 / 缺失？
  3) 证据落在哪个文件的哪一页？

状态定义：
  VERIFIED  索引中已标记为已核验（人工确认）
  PENDING   有对应材料，但尚未核验
  EXPIRED   有材料但有效期已过
  CONFLICT  同名/同类材料存在多份且冲突
  MISSING   没有找到对应材料

用法：
  python evidence_store.py --index 企业资料索引.json --scoring 评分矩阵.json \
      [--facts 企业事实.json] [--today 2026-12-13] --out 评分矩阵_含证据
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date, datetime
from pathlib import Path

VERIFIED, PENDING, MISSING, EXPIRED, CONFLICT = "VERIFIED", "PENDING", "MISSING", "EXPIRED", "CONFLICT"
NOT_REQUIRED = "NOT_REQUIRED"  # 价格类评分点按报价评审，不需要企业证明材料

# 评分点措辞 → 企业资料关键词（按类别扩展，保持可维护）
MATCH_RULES = {
    "资质": ("资质", "证书", "认证", "许可证", "执照", "ISO", "CCC", "等级"),
    "业绩": ("业绩", "合同", "中标", "验收", "供货", "项目", "案例"),
    "人员": ("人员", "简历", "职称", "项目经理", "建造师", "团队", "社保"),
    "技术": ("技术", "专利", "软著", "检测", "参数", "研发", "试验"),
    "财务": ("财务", "审计", "纳税", "营收", "资产负债", "银行", "资信"),
    "服务": ("售后", "服务", "维保", "培训", "响应", "备件", "网点"),
    "信誉": ("信用", "荣誉", "获奖", "奖项", "诚信", "表彰"),
    "生产": ("生产", "产能", "设备", "厂房", "场地", "工艺"),
}

CATEGORY_HINTS = {
    "资质": "资质", "业绩": "业绩", "人员": "人员", "技术": "技术",
    "财务": "财务", "服务": "服务", "信誉": "信誉", "生产": "生产",
}


def _parse_date(s: str | None) -> date | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y-%m", "%Y/%m", "%Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    return None


def load_index(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return data.get("files", [])
    return data if isinstance(data, list) else []


def load_facts(path: str | None) -> dict:
    if not path:
        return {}
    p = Path(path)
    if p.is_dir():
        for name in ("enterprise_facts.json", "facts.json"):
            f = p / name
            if f.is_file():
                return json.loads(f.read_text(encoding="utf-8"))
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def flatten_facts(facts: dict, prefix: str = "") -> list[tuple[str, str]]:
    out = []
    if isinstance(facts, dict):
        for k, v in facts.items():
            key = f"{prefix}.{k}" if prefix else k
            if isinstance(v, (dict, list)):
                out.extend(flatten_facts(v, key))
            elif v not in (None, "", []):
                out.append((key, str(v)))
    elif isinstance(facts, list):
        for i, v in enumerate(facts):
            out.extend(flatten_facts(v, f"{prefix}[{i}]"))
    return out


def entry_status(e: dict, today: date, conflicts: set[str]) -> tuple[str, str]:
    if e.get("path") in conflicts:
        return CONFLICT, "同名文件多份，需人工裁决"
    status = str(e.get("status") or e.get("verification_status") or "pending").lower()
    exp = _parse_date(e.get("expires") or e.get("expiry") or e.get("valid_until"))
    if exp and exp < today:
        return EXPIRED, f"有效期至 {exp.isoformat()}，已过期"
    if status in ("verified", "已核验", "confirmed", "true"):
        return VERIFIED, "索引标记为已核验"
    return PENDING, "有材料但未核验"


def tokenize(text: str) -> list[str]:
    """中文按 2-6 字滑窗 + 英文/数字词，够用且不依赖分词库。"""
    text = re.sub(r"\s+", "", str(text or ""))
    tokens = set(re.findall(r"[A-Za-z][A-Za-z0-9\-]{1,15}", text))
    for n in (2, 3, 4, 6):
        for i in range(0, max(0, len(text) - n + 1)):
            seg = text[i:i + n]
            if re.fullmatch(r"[\u4e00-\u9fa5]+", seg):
                tokens.add(seg)
    return list(tokens)


def score_match(item: dict, entry: dict) -> int:
    """评分点与资料条目的确定性相关度（命中词数 + 类别加成）。"""
    cat = entry.get("category", "")
    content = f"{item.get('content', '')}{item.get('condition', '')}{item.get('category', '')}"
    hay = f"{entry.get('title', '')}{entry.get('path', '')}"
    score = 0
    for token in tokenize(content):
        if len(token) >= 2 and token in hay:
            score += 2
    # 类别词命中
    for dim, words in MATCH_RULES.items():
        if any(w in content for w in words) and cat == dim:
            score += 3
    return score


def match_items(items: list[dict], entries: list[dict], facts: list[tuple[str, str]],
                today: date, threshold: int = 4) -> list[dict]:
    conflicts = set()
    by_title: dict[str, list[str]] = {}
    for e in entries:
        by_title.setdefault(str(e.get("title", "")), []).append(str(e.get("path", "")))
    for paths in by_title.values():
        if len(paths) > 1:
            conflicts.update(paths)

    enriched = []
    for item in items:
        content = str(item.get("content", ""))
        category = str(item.get("category", ""))
        # 价格类评分点由报价决定，不需要企业证明材料
        if category == "价格" or "报价" in content:
            new = dict(item)
            new["enterprise_evidence"] = []
            new["evidence_status"] = NOT_REQUIRED
            new["completeness"] = "not_required"
            enriched.append(new)
            continue
        scored = sorted(((score_match(item, e), e) for e in entries), key=lambda x: -x[0])
        hits = [(s, e) for s, e in scored if s >= threshold][:6]
        evidence = []
        statuses = []
        for s, e in hits:
            st, reason = entry_status(e, today, conflicts)
            evidence.append({
                "file": e.get("path"),
                "title": e.get("title"),
                "category": e.get("category"),
                "page": e.get("page"),
                "sha256": e.get("sha256"),
                "status": st,
                "reason": reason,
                "match_score": s,
            })
            statuses.append(st)

        # 企业事实兜底（catalog/facts 里明确写了的，视为待核验证据）
        fact_hits = [(k, v) for k, v in facts if any(t in f"{k}{v}" for t in tokenize(content) if len(t) >= 3)][:3]
        for k, v in fact_hits:
            evidence.append({"file": "enterprise_facts", "title": k, "value": v,
                             "status": PENDING, "reason": "来自企业事实文件，未附证明", "match_score": 1})
            statuses.append(PENDING)

        if any(s == VERIFIED for s in statuses):
            overall = VERIFIED
        elif any(s == CONFLICT for s in statuses):
            overall = CONFLICT
        elif any(s == EXPIRED for s in statuses):
            overall = EXPIRED
        elif statuses:
            overall = PENDING
        else:
            overall = MISSING

        completeness = "complete" if overall == VERIFIED else ("partial" if evidence else "missing")
        new = dict(item)
        new["enterprise_evidence"] = evidence
        new["evidence_status"] = overall
        new["completeness"] = completeness
        enriched.append(new)
    return enriched


def summarize(items: list[dict]) -> dict:
    counts = {VERIFIED: 0, PENDING: 0, MISSING: 0, EXPIRED: 0, CONFLICT: 0, NOT_REQUIRED: 0}
    for i in items:
        st = i.get("evidence_status", MISSING)
        counts[st] = counts.get(st, 0) + 1
    total = len(items)
    need = total - counts[NOT_REQUIRED]
    return {
        "items": total,
        "by_status": counts,
        "missing_ratio": round(counts[MISSING] / need, 3) if need else 0.0,
        "evidence_backed_ratio": round((counts[VERIFIED] + counts[PENDING]) / need, 3) if need else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="评分点 → 企业证据匹配")
    ap.add_argument("--index", required=True, help="企业资料索引.json")
    ap.add_argument("--scoring", required=True, help="评分矩阵.json")
    ap.add_argument("--facts", help="企业事实 JSON/目录（可选）")
    ap.add_argument("--today", help="核验基准日 YYYY-MM-DD（默认今天）")
    ap.add_argument("--out", required=True, help="输出前缀")
    args = ap.parse_args()

    entries = load_index(args.index)
    matrix = json.loads(Path(args.scoring).read_text(encoding="utf-8"))
    items = matrix.get("items", []) if isinstance(matrix, dict) else matrix
    facts = flatten_facts(load_facts(args.facts))
    today = _parse_date(args.today) or date.today()

    enriched = match_items(items, entries, facts, today)
    out = dict(matrix) if isinstance(matrix, dict) else {"items": items}
    out["items"] = enriched
    out["evidence_summary"] = summarize(enriched)

    dst = Path(args.out)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    s = out["evidence_summary"]
    print(f"证据匹配 -> {dst.with_suffix('.json')}（{s['items']} 个评分点："
          f"VERIFIED {s['by_status'][VERIFIED]} / PENDING {s['by_status'][PENDING]} / "
          f"MISSING {s['by_status'][MISSING]} / EXPIRED {s['by_status'][EXPIRED]} / CONFLICT {s['by_status'][CONFLICT]}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
