#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""type_frameworks.py —— 采购类型（工程/货物/服务）差异化"需撰写章"框架。

用途：根据 analyze_body.py 判断出的项目类型，给写作模版里的 narrative 章（需撰写章）
提供对应的内容框架。三类共用投标函/报价表/偏差表/承诺书等固定章，差异只在"需撰写章"。

用法：
  from type_frameworks import TYPE_FRAMEWORKS, apply_type
  tpl = apply_type(tpl, "货物")
"""
from __future__ import annotations

# 每类：技术章 + 服务章（标题与大纲）。生成时据此逐条应答。
TYPE_FRAMEWORKS = {
    "货物": {
        "技术章": {
            "title": "投标设备技术性能指标的详细描述",
            "outline": [
                "8.1 供货范围与设备配置（型号/容量/电压等级/数量/元器件品牌/供货边界）",
                "8.2 技术参数逐条应答表（序号|名称|单位|招标要求值|投标保证值|偏离）",
                "8.3 结构与性能（外壳防腐/防护等级/温升/噪声/局放/短路耐受/接地/防凝露）",
                "8.4 主要元器件配置（变压器/高低压侧/保护测控/补偿计量）",
                "8.5 执行标准（以招标文件引用版本为准）",
                "8.6 试验与检验（型式试验/出厂试验/交接试验）",
            ],
        },
        "服务章": {
            "title": "技术服务和质保期服务计划",
            "outline": [
                "10.1 服务总述与承诺", "10.2 供货与交付计划", "10.3 安装调试与技术指导",
                "10.4 培训计划", "10.5 质保期与响应时效", "10.6 备品备件与耗材",
                "10.7 售后服务网点与人员", "10.8 应急与故障处理",
            ],
        },
    },
    "工程": {
        "技术章": {
            "title": "施工组织设计",
            "outline": [
                "8.1 工程概况与施工部署", "8.2 施工方案与技术措施（关键工序/工艺）",
                "8.3 施工进度计划与工期保证（横道图/网络图）", "8.4 质量保证体系与措施",
                "8.5 安全文明施工与环境保护", "8.6 人员/机械/材料配置",
                "8.7 季节性施工与应急预案",
            ],
        },
        "服务章": {
            "title": "工程保修与售后服务",
            "outline": [
                "10.1 保修承诺与保修期", "10.2 缺陷责任期内的保修方案",
                "10.3 回访制度", "10.4 应急抢修与响应时限", "10.5 培训与移交",
            ],
        },
    },
    "服务": {
        "技术章": {
            "title": "服务方案",
            "outline": [
                "8.1 服务内容与范围", "8.2 服务流程与工作方法", "8.3 人员配置与组织架构",
                "8.4 服务质量保障措施", "8.5 响应时效与考核机制", "8.6 应急预案与备用资源",
            ],
        },
        "服务章": {
            "title": "服务承诺",
            "outline": [
                "10.1 服务承诺条款", "10.2 响应时间与服务时效", "10.3 服务保障措施",
                "10.4 保密与数据安全", "10.5 持续改进与满意度",
            ],
        },
    },
}


def apply_type(tpl: dict, ptype: str) -> dict:
    """把类型对应的"需撰写章"框架注入写作模版的 narrative 章（按章标题匹配）。"""
    fw = TYPE_FRAMEWORKS.get(ptype)
    if not fw:
        return tpl
    roles = {"技术章", "服务章"}
    # 按角色关键词匹配 narrative 章标题：技术章含"技术/施工/服务方案"，服务章含"服务/保修/质保/承诺"
    for ch in tpl.get("chapters", []):
        if ch.get("type") != "narrative":
            continue
        title = ch.get("title", "")
        if not ch.get("outline"):
            role = None
            if any(k in title for k in ("技术", "施工", "服务方案")):
                role = "技术章"
            elif any(k in title for k in ("服务", "保修", "质保", "承诺")):
                role = "服务章"
            if role and role in fw:
                ch["outline"] = fw[role]["outline"]
    # 若模版里没有 narrative 章，追加类型框架的两章
    has_narrative = any(c.get("type") == "narrative" for c in tpl.get("chapters", []))
    if not has_narrative:
        nxt = 8
        for role in ("技术章", "服务章"):
            tpl.setdefault("chapters", []).append({
                "id": f"ch{nxt:02d}", "no": "八" if role == "技术章" else "十",
                "title": fw[role]["title"], "type": "narrative", "required": True,
                "outline": fw[role]["outline"], "checks": [],
            })
            nxt += 2
    return tpl


if __name__ == "__main__":
    import json
    print(json.dumps(TYPE_FRAMEWORKS, ensure_ascii=False, indent=2))
