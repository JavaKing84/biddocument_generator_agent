#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evidence_store.py —— 证据状态与评分点匹配（企业资料 → 评分点）。

定位：不建数据库，只把「企业资料索引 + 评分矩阵」做确定性关联，回答三件事：
  1) 这个评分点，企业有没有对应材料？
  2) 有材料时，证据状态是 已核验 / 待核验 / 过期 / 冲突 / 缺失？
  3) 证据落在哪个文件的哪一页？

状态定义：
  VERIFIED  人工逐项确认，评分条款与所有证明文件版本均匹配
  PENDING   有对应材料，但尚未核验
  EXPIRED   有材料但有效期已过
  CONFLICT  同名/同类材料存在多份且冲突
  MISSING   没有找到对应材料

用法：
  python evidence_store.py --index 企业资料索引.json --scoring 评分矩阵.json \
      [--facts 企业事实.json] [--review 私有核验记录.json] [--today YYYY-MM-DD] --out 评分矩阵_含证据
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from calendar import monthrange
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

def _expiry_date(value: str | None) -> date | None:
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y-%m", "%Y/%m", "%Y"):
        try:
            parsed = datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
        if fmt == "%Y":
            return date(parsed.year, 12, 31)
        if fmt in ("%Y-%m", "%Y/%m"):
            return parsed.replace(day=monthrange(parsed.year, parsed.month)[1])
        return parsed
    return None


def requirement_fingerprint(item: dict) -> str:
    fields = ("id", "category", "content", "condition", "points", "source_text", "evidence")
    contract = {key: item.get(key) for key in fields}
    text = json.dumps(contract, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_reviews(path: str) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    reviews = data.get("items") if isinstance(data, dict) else None
    if not isinstance(reviews, dict):
        raise ValueError("核验记录需要 items 对象，键为评分点编号")
    for review in reviews.values():
        if not isinstance(review, dict) or not re.fullmatch(
                r"[a-f0-9]{64}", str(review.get("requirement_sha256", ""))):
            raise ValueError("每项核验记录需要有效的 requirement_sha256")
        sources = review.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError("每项核验记录需要至少一个来源")
        for source in sources:
            if (not isinstance(source, dict)
                    or not isinstance(source.get("file"), str) or not source["file"].strip()
                    or not re.fullmatch(r"[a-f0-9]{64}", str(source.get("sha256", "")))
                    or not isinstance(source.get("locator"), str) or not source["locator"].strip()):
                raise ValueError("每份核验证明需要 file、sha256 和 locator")
            if "valid_until" in source:
                value = source["valid_until"]
                if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
                    raise ValueError("valid_until 必须为 YYYY-MM-DD")
    return reviews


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
    exp = _expiry_date(e.get("expires") or e.get("expiry") or e.get("valid_until"))
    if exp and exp < today:
        return EXPIRED, f"索引提示有效期至 {exp.isoformat()}，请核对原件"
    return PENDING, "文件名匹配，待逐项核验原件"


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


def reviewed_sources(review: dict, indexed: dict[str, dict], today: date) -> list[dict]:
    evidence = []
    for source in review["sources"]:
        entry = indexed.get(source["file"])
        status, reason = VERIFIED, "已按评分条件核对原件"
        if not entry or entry.get("sha256") != source["sha256"]:
            status, reason = PENDING, "原件缺失、指纹变化或未计算指纹，须重新核验"
        else:
            expiry = source.get("valid_until") or entry.get("expires") or entry.get("expiry") or entry.get("valid_until")
            expiry_date = _expiry_date(expiry)
            if expiry_date and expiry_date < today:
                status, reason = EXPIRED, f"基准日已超过有效期 {expiry_date.isoformat()}"
            elif expiry and not source.get("valid_until"):
                status, reason = PENDING, "请核对原件并记录准确的 valid_until"
        evidence.append({**source, "status": status, "reason": reason})
    return evidence


def match_items(items: list[dict], entries: list[dict], facts: list[tuple[str, str]],
                today: date, threshold: int = 4, reviews: dict | None = None) -> list[dict]:
    indexed = {e["path"]: e for e in entries if e.get("path")}
    by_title: dict[str, list[dict]] = {}
    for entry in indexed.values():
        if entry.get("title"):
            by_title.setdefault(entry["title"], []).append(entry)
    conflicts = {
        entry["path"] for group in by_title.values() if len(group) > 1
        and len({e.get("sha256") or e["path"] for e in group}) > 1
        for entry in group
    }
    candidates = [
        (entry, f"{entry.get('title', '')} {entry['path']}".lower())
        for entry in indexed.values()
    ]
    enriched = []
    for item in items:
        fingerprint = requirement_fingerprint(item)
        new = {**item, "requirement_sha256": fingerprint}
        review = (reviews or {}).get(item.get("id"))
        evidence = []
        if str(item.get("category", "")).strip() == "价格" and not review:
            overall = NOT_REQUIRED
        elif review and review["requirement_sha256"] == fingerprint:
            evidence = reviewed_sources(review, indexed, today)
            if any(e["status"] == EXPIRED for e in evidence):
                overall = EXPIRED
            elif all(e["status"] == VERIFIED for e in evidence):
                overall = VERIFIED
            else:
                overall = PENDING
        else:
            content = " ".join(str(item.get(key) or "") for key in ("content", "condition", "category")).lower()
            tokens = {token.lower() for token in tokenize(content)}
            dims = {dim for dim, words in MATCH_RULES.items() if any(w.lower() in content for w in words)}
            scored = [(2 * sum(token in title for token in tokens) + 3 * (entry.get("category") in dims), entry)
                      for entry, title in candidates]
            seen = set()
            for score, entry in sorted(scored, key=lambda hit: -hit[0]):
                key = entry.get("sha256") or entry["path"]
                if score < threshold or len(evidence) == 6:
                    break
                if key in seen:
                    continue
                seen.add(key)
                status, reason = entry_status(entry, today, conflicts)
                evidence.append({
                    "file": entry["path"], "title": entry.get("title"), "category": entry.get("category"),
                    "page": entry.get("page"), "sha256": entry.get("sha256"), "status": status,
                    "reason": reason, "match_score": score,
                })

            fact_hits = [(k, v) for k, v in facts if any(t in f"{k}{v}".lower() for t in tokens if len(t) >= 3)][:3]
            for k, v in fact_hits:
                evidence.append({"file": "enterprise_facts", "title": k, "value": v,
                                 "status": PENDING, "reason": "来自企业事实文件，未附证明", "match_score": 1})
            if review:
                new["evidence_review_note"] = "评分条款已变化，须重新核验"
            statuses = {e["status"] for e in evidence}
            overall = next((st for st in (CONFLICT, EXPIRED, PENDING) if st in statuses), PENDING if review else MISSING)

        new["enterprise_evidence"] = evidence
        new["evidence_status"] = overall
        new["completeness"] = {VERIFIED: "complete", NOT_REQUIRED: "not_required", MISSING: "missing"}.get(
            overall, "partial")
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
        "verified_ratio": round(counts[VERIFIED] / need, 3) if need else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="评分点 → 企业证据匹配")
    ap.add_argument("--index", required=True, help="企业资料索引.json")
    ap.add_argument("--scoring", required=True, help="评分矩阵.json")
    ap.add_argument("--facts", help="企业事实 JSON/目录（可选）")
    ap.add_argument("--review", help="私有逐项核验记录 JSON")
    ap.add_argument("--today", type=date.fromisoformat, help="核验基准日 YYYY-MM-DD（默认今天）")
    ap.add_argument("--out", required=True, help="输出前缀")
    args = ap.parse_args()

    entries = load_index(args.index)
    matrix = json.loads(Path(args.scoring).read_text(encoding="utf-8"))
    items = matrix.get("items", []) if isinstance(matrix, dict) else matrix
    facts = flatten_facts(load_facts(args.facts))
    today = args.today or date.today()
    try:
        reviews = load_reviews(args.review) if args.review else None
    except (ValueError, OSError) as exc:
        ap.error(f"核验记录读取失败：{exc}")

    enriched = match_items(items, entries, facts, today, reviews=reviews)
    out = dict(matrix) if isinstance(matrix, dict) else {"items": items}
    out["items"] = enriched
    out["evidence_summary"] = summarize(enriched)
    out["evidence_summary"]["as_of"] = today.isoformat()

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
