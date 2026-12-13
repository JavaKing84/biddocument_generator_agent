#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""collect_info.py —— 信息收集：扫描写作模版槽位 → 生成待填清单 + 项目数据模板。

这是 bid-document-generator 的"第 0 步"：在生成标书前，把模版里所有需要客户提供的
信息（企业信息 + 投标决策值）汇总成一张清单和一份可填空的项目数据模板，客户填完后
再交给 generate_bid.py 生成。

用法：
  python collect_info.py --template 标书写作要求模版.json --out 待填清单
  产出：<out>.md（人读清单）+ <out>.项目数据_模板.json（机器可填空模板）
"""
from __future__ import annotations

import argparse
import json
from collections import OrderedDict
from pathlib import Path

# 来源 → 归类
def classify(source: str) -> str:
    if source.startswith("credit:"):
        return "企业信息（资信库）"
    if source == "tender_doc":
        return "招标文件应给（无需客户填，但须已确认）"
    if source in ("project_data", "manual"):
        return "投标决策值 / 人工确认"
    if source == "derived":
        return "派生（自动换算）"
    if source == "source":
        return "招标文件给定（自动填）"
    return "其他"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True, help="标书写作要求模版.json")
    ap.add_argument("--out", required=True, help="输出前缀（<out>.md / <out>.项目数据_模板.json）")
    args = ap.parse_args()

    tpl = json.loads(Path(args.template).read_text(encoding="utf-8"))

    groups: OrderedDict[str, list[dict]] = OrderedDict()
    for ch in tpl.get("chapters", []):
        for f in ch.get("fields", []):
            src = f.get("source", "")
            grp = classify(src)
            groups.setdefault(grp, [])
            groups[grp].append({
                "slot": f.get("key", ""),
                "label": f.get("label", f.get("key", "")),
                "source": src,
                "章节": ch.get("no", "") + " " + ch.get("title", ""),
                "required": f.get("required", False),
            })

    # 去重（同槽位多章出现）
    seen = set()
    for grp in groups.values():
        dedup = []
        for it in grp:
            k = it["slot"]
            if k in seen:
                continue
            seen.add(k)
            dedup.append(it)
        grp[:] = dedup

    # 项目数据模板：只收 project_data / manual / derived（客户可填或可换算）
    proj_template: dict[str, str] = {}
    for grp_name in ("投标决策值 / 人工确认",):
        for it in groups.get(grp_name, []):
            proj_template.setdefault(it["slot"], "")
    # 布尔量提示字段
    proj_template.setdefault("是否委托代理人", "false")
    proj_template.setdefault("是否联合体投标", "false")
    proj_template.setdefault("是否代理商投标", "false")
    proj_template.setdefault("是否有失信行为", "false")

    # 写 md 清单
    md = ["# 待填信息清单（生成标书前必填）", "",
          "> 请按以下清单补齐信息，填进 `项目数据.json` 与 `企业资信库` 后，再运行 generate_bid.py。", ""]
    for grp, items in groups.items():
        md.append(f"## {grp}（{len(items)} 项）")
        for it in items:
            mark = " *必填*" if it.get("required") else ""
            md.append(f"- `{it['slot']}`{mark}　——　{it['label']}　（{it['章节']}）")
        md.append("")
    md += ["## 说明", "",
           "- 「投标决策值」请在 `项目数据.json` 里填（报价/税率/交货期/签署日期等，不得编造）；",
           "- 「企业信息」请放入企业资信库 `data_workspace/enterprise_credit_data/` 对应目录；",
           "- 缺「招标文件应给」项时，请先确认招标文件正文，否则生成结果为 `【待招标文件确认】`。", ""]

    Path(args.out + ".md").write_text("\n".join(md), encoding="utf-8")
    Path(args.out + ".项目数据_模板.json").write_text(
        json.dumps(proj_template, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    total = sum(len(v) for v in groups.values())
    print(f"待填清单 -> {args.out}.md（{total} 项，分 {len(groups)} 类）")
    print(f"项目数据模板 -> {args.out}.项目数据_模板.json（{len(proj_template)} 个键）")


if __name__ == "__main__":
    main()
