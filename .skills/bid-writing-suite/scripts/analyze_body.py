#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyze_body.py —— 招标正文解析器（须知前附表 / 技术规范书 / 评分办法 / 否决条款）。

输入：extract.py 导出的 JSON（一个或多个，docx/xlsx 均可）。
输出：正文分析.md + 正文分析.json —— 客观事实抽取结果，供后续写作模版回填。

用法：
  python analyze_body.py --in a.json [b.json c.json ...] --out 正文分析
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

# 前附表关键条款：条款号/名称关键字 -> 归类
FACT_KEYS = [
    ("响应有效期", ["响应有效期", "有效期"]),
    ("响应保证金", ["保证金"]),
    ("近年财务年份", ["财务状况的年份", "财务状况"]),
    ("备选方案", ["备选方案"]),
    ("联合体", ["联合体"]),
    ("递交方式", ["递交方式", "网盘", "纸质"]),
    ("成交方式", ["成交方式", "成交供应商数量"]),
    ("报价方式", ["报价方式"]),
    ("最高限价", ["最高限价"]),
    ("评分权重", ["分值权重", "分值构成"]),
    ("盖章要求", ["盖章"]),
    ("资格审查", ["资格审查"]),
    ("交货地点", ["交货地点"]),
    ("采购规模", ["采购规模"]),
]

# 否决信号句
VETO_PAT = re.compile(
    r"([^。；;\n]{0,60}(?:否决|废标|无效响应|无效报价|不予受理|予以拒收|拒收|视为无效|取消.{0,6}资格|不得|不接受)[^。；;\n]{0,80})"
)


def load(p: str) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def all_tables(payloads: list[dict]):
    """把所有 docx/xlsx 的表格拍平成 rows 列表，带来源。"""
    out = []
    for pl in payloads:
        src = pl.get("file", "")
        if pl.get("kind") == "docx":
            for b in pl.get("blocks", []):
                if b["kind"] == "tbl":
                    out.append((src, b["rows"]))
        elif pl.get("kind") == "xlsx":
            for s in pl.get("sheets", []):
                out.append((src, s["rows"]))
    return out


def all_text(payloads: list[dict]):
    """把所有段落/单元格文本拼成 (来源文件, 文本, 页码) 三元组。

    页码只在 PDF 解析结果里存在（extract.py 的 pages[].i）；docx/xlsx 无页概念，置 None。
    """
    parts = []
    for pl in payloads:
        src = pl.get("file", "")
        if pl.get("kind") == "docx":
            for b in pl.get("blocks", []):
                if b["kind"] == "p":
                    parts.append((src, b["text"], None))
                elif b["kind"] == "tbl":
                    for r in b["rows"]:
                        parts.append((src, " ".join(r), None))
        elif pl.get("kind") == "xlsx":
            for s in pl.get("sheets", []):
                for r in s["rows"]:
                    parts.append((src, " ".join(r), s.get("name")))
        elif pl.get("kind", "").startswith("pdf"):
            for p in pl.get("pages", []):
                parts.append((src, p["text"], p.get("i")))
    return parts


def find_forward_schedule(tables):
    """在表格里找『须知前附表』主表（含 条款号/条款名称/编列内容 列），返回关键事实 dict。"""
    facts: dict[str, str] = {}
    for src, rows in tables:
        header = rows[0] if rows else []
        joined_header = " ".join(header)
        # 前附表特征：列头含『条款名称』和『编列内容』
        if "条款名称" not in joined_header and "编列内容" not in joined_header:
            continue
        # 找 条款名称 / 编列内容 列下标
        name_col = next((i for i, h in enumerate(header) if "条款名称" in h), 1)
        content_col = next((i for i, h in enumerate(header) if "编列内容" in h), len(header) - 1)
        for r in rows[1:]:
            if len(r) <= content_col:
                continue
            name = r[name_col] if len(r) > name_col else ""
            content = r[content_col] if len(r) > content_col else ""
            if not content.strip():
                continue
            for key, kws in FACT_KEYS:
                if any(k in name for k in kws):
                    facts.setdefault(key, []).append(content.strip())
        break
    # 转成单字符串
    return {k: " ".join(v) if isinstance(v, list) else v for k, v in facts.items()}


def find_veto(payloads):
    """抽取否决类句子，返回 (句子列表, 证据列表)。

    证据保留来源文件与页码，供评分矩阵/veto 清单回溯原文。
    """
    hits: list[str] = []
    evidence: list[dict] = []
    for src, txt, page in all_text(payloads):
        if not txt.strip():
            continue
        for m in VETO_PAT.finditer(txt):
            s = m.group(1).strip()
            if len(s) > 6 and s not in hits:
                hits.append(s)
                evidence.append({"text": s, "file": src, "page": page})
            if len(hits) >= 60:
                break
        if len(hits) >= 60:
            break
    return hits[:60], evidence[:60]


def find_param_tables(tables):
    """在技术规范书里找参数表（含『指标项/指标内容/建议配置』列）。"""
    params = []
    for src, rows in tables:
        if not rows:
            continue
        header = rows[0]
        joined = " ".join(header)
        if "指标项" not in joined and "指标内容" not in joined:
            continue
        name_col = next((i for i, h in enumerate(header) if "指标项" in h), None)
        content_col = next((i for i, h in enumerate(header) if "指标内容" in h), None)
        if name_col is None and content_col is None:
            continue
        # 找到表头上一行的物资名（通常表前有"3.1 抱杆"这类段落，这里退而取第一列分组）
        for r in rows[1:]:
            if len(r) <= max(name_col or 0, content_col or 0):
                continue
            item = r[name_col] if name_col is not None else ""
            content = r[content_col] if content_col is not None else ""
            if item.strip() or content.strip():
                params.append({"指标项": item.strip(), "指标内容": content.strip()})
    return params


def find_score_tables(tables):
    """找评分相关表格（含『评分』『分值』『评审要素』）。"""
    found = []
    for src, rows in tables:
        if not rows:
            continue
        joined_head = " ".join(rows[0])
        if any(k in joined_head for k in ("评分", "评审要素", "分值")):
            found.append({"来源": src, "表头": rows[0], "行数": len(rows) - 1})
    return found


# 采购类型信号（工程/货物/服务），按全文关键词打分
TYPE_SIGNALS = {
    "工程": ["施工", "土建", "总承包", "EPC", "工期", "竣工", "开工", "工程量清单", "混凝土", "脚手架"],
    "服务": ["运维", "咨询服务", "维保", "劳务", "代维", "人天", "服务方案", "运营服务", "监理服务", "检测服务"],
    "货物": ["物资", "货物", "设备", "规格型号", "技术参数", "供货", "货物清单", "分项报价", "变压器", "机柜", "杆塔", "材料", "备品备件"],
}


def judge_type(payloads) -> dict:
    """判断采购类型：工程 / 货物 / 服务（默认货物）。"""
    text = " ".join(item[1] for item in all_text(payloads))
    scores = {t: sum(text.count(k) for k in kws) for t, kws in TYPE_SIGNALS.items()}
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        best = "货物"
    return {"类型": best, "依据": scores, "说明": f"关键词得分最高为「{best}」，未命中时默认货物类"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inputs", nargs="+", required=True, help="extract.py 导出的 JSON（可多个）")
    ap.add_argument("--out", required=True, help="输出前缀（生成 <out>.json / <out>.md）")
    args = ap.parse_args()

    payloads = [load(p) for p in args.inputs]
    tables = all_tables(payloads)

    facts = find_forward_schedule(tables)
    veto, veto_evidence = find_veto(payloads)
    params = find_param_tables(tables)
    scores = find_score_tables(tables)
    ptype = judge_type(payloads)

    # 项目信息：从第一段找 项目名称/编号
    project = {}
    for src, txt, page in all_text(payloads):
        if "项目名称" in txt or "采购编号" in txt or "项目编号" in txt:
            project.setdefault("线索", txt.strip()[:200])
            if len(project) >= 3:
                break

    result = {
        "项目信息": project,
        "项目类型": ptype,
        "关键条款": facts,
        "否决条款": veto,
        "否决条款证据": veto_evidence,
        "技术参数": params,
        "评分相关表": scores,
    }

    out_json = Path(args.out + ".json")
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# 招标正文分析", "", f"## 项目类型：{ptype['类型']}（{ptype['依据']}）"]
    for k, v in facts.items():
        md.append(f"- **{k}**：{v}")
    md += ["", "## 否决条款（节选）"]
    for v in veto:
        md.append(f"- {v}")
    md += ["", "## 技术参数要求"]
    for p in params:
        md.append(f"- {p['指标项']}：{p['指标内容']}")
    md += ["", "## 评分相关表"]
    for s in scores:
        md.append(f"- {s['来源']}：表头={' / '.join(s['表头'][:4])}，{s['行数']} 行")
    Path(args.out + ".md").write_text("\n".join(md), encoding="utf-8")

    print(f"正文分析 -> {out_json}（类型 {ptype['类型']}，关键条款 {len(facts)} 项，否决 {len(veto)} 条，参数 {len(params)} 条，评分表 {len(scores)} 张）")


if __name__ == "__main__":
    main()
