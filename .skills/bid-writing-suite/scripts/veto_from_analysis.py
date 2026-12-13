#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""veto_from_analysis.py —— 把「正文分析」里的否决条款转成 check_bid 可用的 veto.json。

为什么需要它：analyze_body.py 把否决句抽出来了，但 check_bid.py --veto 需要
{items:[{id,type,content,severity,keywords}]} 结构。此前这步靠人工手改，容易漏。
本脚本是确定性的桥接层：不做语义判断，只做分类、编号、关键词抽取与证据附带。

输入：
  --analysis  正文分析.json（analyze_body.py 产出，含「否决条款」与「否决条款证据」）
  --extra     可选，追加条款 JSON（数组或 {items:[...]}），与自动结果合并去重
输出：
  --out       veto.json
退出码：0 正常；2 输入不可用。

关键词规则（确定性）：
  1) 先按"材料/动作"词典在句中命中（投标保证金、营业执照、资质证书……）；
  2) 兜底取句中不含标点的最长短语（2-16 字），保证 check_bid 有可检索词；
  3) 仍抽不到则 keywords 为空并在 note 标"需人工确认响应位置"。
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

# 资格性/否决类信号 → invalidBid；其余进 rejectionItem（符合性/负偏离）
INVALID_SIGNALS = ("资格", "无效", "否决", "废标", "不予受理", "拒收", "取消投标")

# 关键词词典：命中即作为检索词，覆盖标书里最常见的证明材料与动作
KEYWORD_LEXICON = (
    "投标保证金", "投标有效期", "营业执照", "资质证书", "安全生产许可证", "法定代表人",
    "授权委托书", "联合体协议", "财务状况", "审计报告", "业绩", "合同", "验收",
    "技术参数", "检测报告", "偏离表", "报价", "税率", "交货期", "工期", "质保期",
    "签字", "盖章", "密封", "装订", "正本", "副本", "电子投标", "CA证书", "诚信",
    "失信", "行贿", "围标", "串标", "分包", "转包", "样品", "备品备件", "售后服务",
)

SPLIT_RX = re.compile(r"[，。；;、：:（）()\s]+")
CLEAN_RX = re.compile(r"[^\u4e00-\u9fa5A-Za-z0-9]")


def classify(text: str) -> tuple[str, str]:
    if any(k in text for k in INVALID_SIGNALS):
        return "invalidBid", "critical"
    return "rejectionItem", "warning"


def extract_keywords(text: str) -> list[str]:
    hits = [k for k in KEYWORD_LEXICON if k in text]
    if hits:
        return hits[:6]
    # 兜底：取最长短语
    parts = [SPLIT_RX.sub("", p) for p in SPLIT_RX.split(text)]
    parts = [p for p in parts if 2 <= len(p) <= 16]
    if not parts:
        return []
    parts.sort(key=len, reverse=True)
    return [parts[0]]


def load_items(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        for key in ("items", "否决条款", "veto"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            data = [data]
    return [x for x in data if isinstance(x, (dict, str))]


def main() -> int:
    ap = argparse.ArgumentParser(description="正文分析 → veto.json")
    ap.add_argument("--analysis", required=True, help="正文分析.json")
    ap.add_argument("--extra", help="追加条款 JSON（可选）")
    ap.add_argument("--out", required=True, help="输出 veto.json")
    args = ap.parse_args()

    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    sentences = analysis.get("否决条款") or []
    evidence_list = analysis.get("否决条款证据") or []
    evidence_by_text = {e.get("text"): e for e in evidence_list if isinstance(e, dict)}

    if not sentences:
        print("正文分析中没有「否决条款」，未生成 veto.json（确认招标文件是否真的没有否决条款）")
        return 2

    items = []
    seen = set()
    for i, text in enumerate(sentences, 1):
        if isinstance(text, dict):
            text = text.get("text", "")
        text = str(text).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        vtype, severity = classify(text)
        ev = evidence_by_text.get(text, {})
        keywords = extract_keywords(text)
        items.append({
            "id": f"VETO-{len(items) + 1:03d}",
            "type": vtype,
            "severity": severity,
            "content": text,
            "keywords": keywords,
            "evidence": {"file": ev.get("file", ""), "page": ev.get("page")},
            "responded": False,
            "note": "" if keywords else "未能自动抽取关键词，需人工确认响应位置",
        })

    extra = load_items(args.extra) if args.extra else []
    for raw in extra:
        if isinstance(raw, str):
            text = raw
            vtype, severity = classify(raw)
            keywords = extract_keywords(raw)
        else:
            text = raw.get("content") or raw.get("text") or ""
            vtype = raw.get("type") or classify(text)[0]
            severity = raw.get("severity") or ("critical" if vtype == "invalidBid" else "warning")
            keywords = raw.get("keywords") or extract_keywords(text)
        text = str(text).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        items.append({
            "id": f"VETO-{len(items) + 1:03d}",
            "type": vtype,
            "severity": severity,
            "content": text,
            "keywords": keywords,
            "evidence": {"file": "", "page": None},
            "responded": False,
            "note": "" if keywords else "未能自动抽取关键词，需人工确认响应位置",
        })

    out = {
        "source": Path(args.analysis).name,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "summary": {
            "total": len(items),
            "invalid_bid": sum(1 for x in items if x["type"] == "invalidBid"),
            "rejection_item": sum(1 for x in items if x["type"] != "invalidBid"),
        },
        "items": items,
    }
    dst = Path(args.out)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"veto.json -> {dst}（{len(items)} 条：invalidBid {out['summary']['invalid_bid']} / "
          f"rejectionItem {out['summary']['rejection_item']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
