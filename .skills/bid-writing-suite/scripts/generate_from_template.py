#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""generate_bid.py —— 投标标书生成技能主脚本（纯标准库，无第三方依赖）。

输入：
  --template  <标书写作要求模版.json>   （由 bid-tender-analyzer 产出，v1.1 含 verbatim）
  --project   <项目数据.json>           （报价/税率/交货期/日期/条件布尔量，可含 slots 覆盖）
  --credit    <企业资信目录>            （可选；为空时 credit 类槽位产出【待补：…】）
  --out       <输出目录>                （生成逐章 .md + 数据上下文 + 生成清单）

流程：
  1) 载入模版与项目数据，构建数据上下文（槽位 -> 值）；
  2) 按 §0.5 装配流水线逐章渲染：fixed_form 章只填空（逐字 verbatim），
     条件章按项目数据跳过，narrative 章按 outline 生成骨架；
  3) 写逐章 .md、00_数据上下文.json、00_生成清单.md、00_取材清单.json，
     取材清单记录每章用了哪些企业资信、哪些仍是占位，便于逐章追溯。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

# --------------------------------------------------------------------------
# 中文金额大写（人民币，支持整数元；小数四舍五入到分）
# --------------------------------------------------------------------------
_CN_NUM = "零壹贰叁肆伍陆柒捌玖"
_CN_UNIT = ["", "拾", "佰", "仟"]
_CN_SECT = ["", "万", "亿", "万亿"]


def _section_upper(n: int) -> str:
    out, zero = "", False
    unit = 0
    while n > 0:
        d = n % 10
        if d == 0:
            if out:
                zero = True
        else:
            if zero:
                out = "零" + out
                zero = False
            out = _CN_NUM[d] + _CN_UNIT[unit] + out
        n //= 10
        unit += 1
    return out


def rmb_upper(amount) -> str:
    """把金额（int/float/str）转成人民币大写，如 1234567 -> 壹佰贰拾叁万肆仟伍佰陆拾柒元整。"""
    if isinstance(amount, str):
        amount = amount.replace(",", "").replace("元", "").strip()
        try:
            amount = float(amount)
        except ValueError:
            return f"【待换算：{amount}】"
    amount = round(float(amount), 2)
    yuan = int(amount)
    jiao_fen = int(round((amount - yuan) * 100))
    parts: list[str] = []
    if yuan == 0:
        parts.append("零元")
    else:
        secs: list[int] = []
        n = yuan
        while n > 0:
            secs.append(n % 10000)
            n //= 10000
        for i in range(len(secs) - 1, -1, -1):
            s = _section_upper(secs[i])
            if not s:
                continue
            parts.append(s + _CN_SECT[i])
        parts[-1] += "元"
    if jiao_fen == 0:
        parts.append("整")
    else:
        j, f = divmod(jiao_fen, 10)
        if j:
            parts.append(_CN_NUM[j] + "角")
        if f:
            parts.append(_CN_NUM[f] + "分")
    return "".join(parts)


# --------------------------------------------------------------------------
# 槽位来源提示：不在上下文里的槽位，按此表决定占位文案
# --------------------------------------------------------------------------
TENDER_DOC_SLOTS = {
    "保证金金额", "收款账户", "技术规格书", "评标办法", "投标截止时间",
    "交货地点", "质保期要求", "报价口径",
}
CREDIT_HINTS = {
    "投标人名称": "营业执照",
    "法定代表人姓名": "营业执照",
    "姓名": "法人信息",
    "性别": "法人信息",
    "年龄": "法人信息",
    "职务": "法人信息",
    "法人身份证号": "法人身份证",
    "代理人姓名": "委托代理人身份证",
    "代理人身份证号": "委托代理人身份证",
    "地址": "供应商基本情况表",
    "投标人地址": "供应商基本情况表",
    "网址": "供应商基本情况表",
    "电话": "供应商基本情况表",
    "传真": "供应商基本情况表",
    "邮编": "供应商基本情况表",
    "注册资金": "供应商基本情况表",
    "成立时间": "供应商基本情况表",
    "注册地址": "供应商基本情况表",
    "邮政编码": "供应商基本情况表",
    "员工总数": "供应商基本情况表",
    "联系人": "供应商基本情况表",
    "法定代表人电话": "供应商基本情况表",
    "资质证书1类型": "资质证书", "资质证书1等级": "资质证书", "资质证书1编号": "资质证书",
    "资质证书2类型": "资质证书", "资质证书2等级": "资质证书", "资质证书2编号": "资质证书",
    "资质证书3类型": "资质证书", "资质证书3等级": "资质证书", "资质证书3编号": "资质证书",
    "资质证书4类型": "资质证书", "资质证书4等级": "资质证书", "资质证书4编号": "资质证书",
    "基本账户开户银行": "开户许可证",
    "基本账户银行账号": "开户许可证",
    "近三年营业额": "审计报告",
    "关联企业情况": "供应商基本情况表/股东出资",
    "投标设备制造商名称": "制造商信息",
    "制造商资质证书": "制造商资质",
    "产品名称": "经营业绩", "规格和型号": "经营业绩", "项目名称": "经营业绩",
    "买方名称": "经营业绩", "买方联系人及电话": "经营业绩",
    "合同价格": "经营业绩", "签约合同价": "经营业绩",
    "项目概况及投标人履约情况": "经营业绩",
    "制造商名称": "制造商", "制造商地址": "制造商",
    "国家或地区名称": "制造商",
    "设备名称": "项目数据/制造商",
    "单位资质证书": "资质证书",
    "项目经理信息": "人员资质",
    "技术负责人信息": "人员资质",
}
DERIVED_DEFAULT = {
    "其他补充说明": "无",
    "质量承诺": "符合国家及行业标准、满足招标文件技术要求",
    "备注": "无",
    "委托期限": "自签署之日起至本项目合同签订之日止",
}


# --------------------------------------------------------------------------
# 输出：章节归类（商务标书 / 技术标书）+ 文件名生成
# --------------------------------------------------------------------------
def chapter_bundle(ch: dict) -> str:
    """把章节归入 商务 / 技术。优先用模版里显式的 bundle 字段。"""
    if ch.get("bundle") in ("商务", "技术"):
        return ch["bundle"]
    full = f"{ch.get('no', '')}{ch.get('title', '')}"
    if any(k in full for k in ["技术", "性能", "参数", "检测", "报告", "施工", "供货", "配置", "质保", "服务", "材料", "产品"]):
        return "技术"
    return "商务"


def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", name)


def chapter_filename(idx: int, ch: dict) -> str:
    no = ch.get("no", "")
    title = ch.get("title") or "章节"
    head = f"{no}_{title}" if no else title
    return f"{idx:02d}_{_safe(head)}.md"


def _heading(title: str) -> str:
    return f"# {title}\n"


def _fill(text: str, context: dict, resolve) -> str:
    """替换 {{槽位}}，未命中由 resolve 兜底。"""
    def repl(m: re.Match) -> str:
        slot = m.group(1)
        return context.get(slot, resolve(slot))
    return re.sub(r"\{\{\s*([^{}]+?)\s*\}\}", repl, text)


def resolve_slot(slot: str, context: dict) -> str:
    if slot in DERIVED_DEFAULT:
        return DERIVED_DEFAULT[slot]
    if slot in TENDER_DOC_SLOTS:
        return "【待招标文件确认】"
    hint = CREDIT_HINTS.get(slot, slot)
    return f"【待补：{hint}】"


def fmt_amount(v) -> str:
    """金额格式化为千分位、两位小数；非数值原样返回。"""
    if isinstance(v, (int, float)):
        return f"{float(v):,.2f}"
    return str(v)


def render_narrative(ch: dict, plan_ch: dict | None = None) -> str:
    """narrative 章：按评分点（有任务卡时）或 outline 生成应答骨架。

    有章节任务卡时，每个评分点占一个小节，标题贴评分点措辞，正文留【待补】，
    这样"评分点 → 章节段落"的对应关系在生成物里可见，而不是只存在于报告里。
    """
    lines: list[str] = []
    lines.append("> [推断] 本框架以招标文件技术规格书为准；未获得技术规格书时为应答骨架，正文待补。\n")
    items = (plan_ch or {}).get("scoring_items") or []
    if items:
        lines.append(f"> 本章对应 {len(items)} 个评分点，合计 "
                     f"{(plan_ch or {}).get('total_points', 0)} 分；按评分点分节响应。\n")
        for i in items:
            head = str(i.get("content") or i.get("id") or "").strip()[:40] or "评分点"
            lines.append(f"## {head}\n")
            meta = [f"评分点 {i.get('id')}"]
            if i.get("points") is not None:
                meta.append(f"{i['points']} 分")
            lines.append("> " + "｜".join(meta) + "\n")
            if i.get("condition"):
                lines.append(f"**得分条件**：{i['condition']}\n")
            if i.get("strategy"):
                lines.append(f"**响应策略**：{i['strategy']}\n")
            ev = i.get("evidence") or {}
            if ev:
                lines.append(f"**招标依据**：{ev.get('file', '')}"
                             + (f" 第 {ev.get('page')} 页" if ev.get("page") else "") + "\n")
            status = i.get("evidence_status")
            sources = i.get("enterprise_evidence") or []
            if status == "VERIFIED" and sources and all(
                    source.get("file") and source.get("locator") for source in sources):
                lines.append("**企业证明**：" + "；".join(
                    f"{source['file']}（{source['locator']}）" for source in sources) + "\n")
            elif status != "NOT_REQUIRED":
                lines.append("**企业证明**：【待补：该评分点的证明材料或核验记录】\n")
            lines.append("【待补：正文（依据招标文件技术规格书 + 对应资信库）】\n")
        return "\n".join(lines)
    for i, item in enumerate(ch.get("outline", []), 1):
        lines.append(f"## {item}\n")
        lines.append("【待补：正文（依据招标文件技术规格书 + 对应资信库）】\n")
    if ch.get("attachments"):
        lines.append("\n## 附件清单\n")
        for a in ch["attachments"]:
            lines.append(f"- {a}")
        lines.append("")
    return "\n".join(lines)


def render_attachment(ch: dict, context: dict, resolve) -> str:
    """attachment 章（七二/七五 等）：附件清单 + 原文注（verbatim）。"""
    lines: list[str] = []
    if ch.get("attachments"):
        lines.append("**附件清单**\n")
        for a in ch["attachments"]:
            lines.append(f"- {a}")
        lines.append("")
    if ch.get("verbatim"):
        lines.append(_fill(ch["verbatim"], context, resolve))
        lines.append("")
    return "\n".join(lines)


def post_process(ch_id: str, text: str, project: dict) -> str:
    """章级生成规则：偏差表默认无偏差、失信说明二选一。"""
    if ch_id == "ch05":
        deviations = project.get("偏差列表")
        if not deviations:
            # 偏差表第 1 行仍是占位（{{}} 或【待补/待招标/待定】）时，替换为“无偏差”行
            m = re.search(r"\|[ ]*1[ ]*\|[^\n]*\n", text)
            if m and re.search(r"\{\{|【待补|【待招标|【待定", m.group(0)):
                text = text.replace(m.group(0), "| 1 | 无 | 无 | 无偏差，完全响应招标文件全部要求 |\n", 1)
        return text
    if ch_id == "ch11":
        has_issue = project.get("是否有失信行为", False)
        if not has_issue:
            # 删除“有待认定处理的失信行为”那句 + 失信表格
            text = re.sub(r"1．截止本次投标，我方参与中国石油物资有限公司西南分公司组织实施的其他招标项目中有待认定处理的失信行为，详见下表。\s*\n", "", text)
            text = re.sub(r"\n\[表格开始\]\n\| 招标项目编号[^\[]*\[表格结束\]", "", text, flags=re.S)
        else:
            text = re.sub(r"1．截止本次投标，我方参与中国石油物资有限公司西南分公司组织实施的其他招标项目中无认定处理期间失信行为。\s*\n", "", text)
        return text
    return text


def iter_template_slots(template: dict) -> list[str]:
    """列出模版中出现过的全部槽位名（去重，保持出现顺序）。"""
    seen: list[str] = []
    for ch in template.get("chapters", []):
        texts = [ch.get("verbatim") or ""]
        texts += [str(x) for x in (ch.get("outline") or [])]
        for f in ch.get("fields") or []:
            if isinstance(f, dict) and f.get("key"):
                seen.append(str(f["key"]))
        for text in texts:
            seen.extend(re.findall(r"\{\{\s*([^{}]+?)\s*\}\}", text))
    out = []
    for s in seen:
        if s not in out:
            out.append(s)
    return out


def chapter_slots(ch: dict) -> list[str]:
    slots: list[str] = []
    if ch.get("verbatim"):
        slots.extend(re.findall(r"\{\{\s*([^{}]+?)\s*\}\}", ch["verbatim"]))
    for f in ch.get("fields") or []:
        if isinstance(f, dict) and f.get("key"):
            slots.append(str(f["key"]))
    out = []
    for s in slots:
        if s not in out:
            out.append(s)
    return out


def should_skip(ch: dict, project: dict) -> bool:
    """按章节标题判断条件章是否跳过（不再依赖硬编码 ch02a/ch03/ch07f）。

    标题命中不到的章节一律不跳过，避免"模版换了 id 就把正文章节误删"。
    """
    def truthy(v) -> bool:
        return v in (True, "true", "是", "1", 1, "yes")

    title = str(ch.get("title") or "")
    if ch.get("required") is False:
        return True
    if "联合体" in title:
        return not truthy(project.get("是否联合体投标"))
    if "授权委托书" in title:
        return not truthy(project.get("是否委托代理人"))
    if "法定代表人身份证明" in title:
        return truthy(project.get("是否委托代理人"))
    if "制造商授权" in title or "代理商" in title:
        return not truthy(project.get("是否代理商投标"))
    return False


def build_context(template: dict, project: dict) -> dict:
    ctx: dict = {}
    proj = template.get("project", {})
    ctx["招标人名称"] = proj.get("purchaser", "【待招标文件确认】")
    ctx["招标人名称或招标代理机构"] = proj.get("organizer", proj.get("purchaser", "【待招标文件确认】"))
    ctx["项目名称"] = proj.get("name", "【待招标文件确认】")

    # 项目数据直接进入上下文（顶层键即槽位名）
    for k, v in project.items():
        if k in ("slots", "偏差列表"):
            continue
        ctx[k] = v

    # 派生
    if "签署日期" in ctx and ctx["签署日期"]:
        try:
            d = datetime.strptime(str(ctx["签署日期"]), "%Y-%m-%d")
            ctx["年"], ctx["月"], ctx["日"] = str(d.year), str(d.month), str(d.day)
        except ValueError:
            pass
    if "投标报价" in ctx:
        ctx["投标报价"] = fmt_amount(ctx["投标报价"])
        ctx["投标报价大写"] = rmb_upper(ctx["投标报价"])
    if "交货期" in ctx and "交付时间" not in ctx:
        ctx["交付时间"] = ctx["交货期"]
    if "是否委托代理人" in ctx:
        if ctx.get("是否委托代理人") in (True, "true", "是", "1", 1):
            ctx["签字人"] = ctx.get("委托代理人姓名") or "【待补：委托代理人】"
        else:
            ctx["签字人"] = ctx.get("法定代表人姓名") or "【待补：法定代表人】"

    # 项目数据里显式给的 slots 覆盖一切
    for k, v in (project.get("slots") or {}).items():
        ctx[k] = v

    return ctx


def main() -> None:
    ap = argparse.ArgumentParser(description="按标书写作要求模版生成投标文件（商务标书/技术标书）")
    ap.add_argument("--template", required=True, help="标书写作要求模版.json")
    ap.add_argument("--project", required=True, help="项目数据.json / 已填数据.json")
    ap.add_argument("--credit", help="企业资信目录（可选）")
    ap.add_argument("--plan", help="章节任务卡.json（chapter_plan.py 产出，可选；提供后按评分点分节生成）")
    ap.add_argument("--out", required=True, help="输出目录")
    ap.add_argument("--type", help="采购类型：工程/货物/服务（缺省从模版读取）")
    ap.add_argument("--destroy-input", action="store_true", help="生成后销毁项目数据文件（隐私）")
    args = ap.parse_args()

    tpl = json.loads(Path(args.template).read_text(encoding="utf-8"))
    project = json.loads(Path(args.project).read_text(encoding="utf-8"))

    # 章节任务卡：评分点 → 章节（可选输入，生成阶段真正消费评分矩阵）
    plan_chapters: dict[str, dict] = {}
    plan_data = None
    if args.plan:
        try:
            plan_data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            plan_chapters = {c["id"]: c for c in plan_data.get("chapters", []) if c.get("id")}
            print(f"[info] 章节任务卡：{len(plan_chapters)} 章，"
                  f"{sum(1 for c in plan_chapters.values() if c.get('scoring_items'))} 章含评分点")
        except Exception as exc:
            print(f"[warn] 章节任务卡加载失败，按模版 outline 生成：{exc}")

    # 类型感知：缺省从模版 project.类型 / 项目类型 读取
    ptype = args.type or (tpl.get("project", {}).get("类型") or (tpl.get("项目类型") or {}).get("类型"))
    if ptype:
        try:
            from type_frameworks import apply_type
            tpl = apply_type(tpl, ptype)
        except Exception:
            pass

    context = build_context(tpl, project)

    # 企业资信回填：只回填可映射且有确定值的字段（enterprise_data 的治理规则）
    credit_data = None
    credit_slots: set[str] = set()
    if args.credit:
        try:
            import enterprise_data as ed
            credit_data = ed.load(args.credit)
            if credit_data.get("conflicts"):
                print(f"[warn] 企业资信存在 {len(credit_data['conflicts'])} 处冲突，以受治理字典为准，请人工核对")
            for slot in iter_template_slots(tpl):
                if slot in context:
                    continue
                _, field = ed.value_for_label(slot)
                if not field:
                    continue
                value = ed.lookup(credit_data, field)
                if value not in (None, ""):
                    context[slot] = str(value)
                    credit_slots.add(slot)
            if credit_data.get("source_files"):
                print(f"[info] 企业资信来源：{', '.join(Path(p).name for p in credit_data['source_files'])}")
        except Exception as exc:  # 资信缺失不应阻断生成
            print(f"[warn] 企业资信加载失败，credit 槽位保持占位：{exc}")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    produced: list[str] = []
    skipped: list[str] = []
    residual: list[str] = []

    # 条件章跳过判定（按标题语义，见 should_skip）
    skip_set: set[str] = set()
    for c in tpl.get("chapters", []):
        if should_skip(c, project):
            skip_set.add(c["id"])

    chapters = tpl.get("chapters", [])
    by_id = {c["id"]: c for c in chapters}

    # 组装成文件：按 商务标书 / 技术标书 分组，动态命名
    produced_files: dict[str, str] = {}
    source_trace: list[dict] = []
    order = 0
    for cid in [c["id"] for c in chapters]:
        if cid in skip_set:
            skipped.append(cid)
            continue
        ch = by_id[cid]
        ctype = ch.get("type")
        plan_ch = plan_chapters.get(cid)
        if ctype == "narrative":
            text = render_narrative(ch, plan_ch)
        elif ctype == "attachment" and not ch.get("verbatim"):
            text = render_attachment(ch, context, lambda s: resolve_slot(s, context))
        else:
            base = ch.get("verbatim") or ""
            text = _fill(base, context, lambda s: resolve_slot(s, context))
            if not ch.get("verbatim") and ch.get("fields"):
                # 无 verbatim 的 fixed_form（防御）：按 fields 罗列
                text = "\n".join(f"- {f.get('label') or f.get('key')}：{{{{{f.get('key')}}}}}" for f in ch["fields"])
                text = _fill(text, context, lambda s: resolve_slot(s, context))
        text = post_process(cid, text, project)
        no = ch.get("no", "")
        title = f"{no}、{ch['title']}" if no else ch["title"]
        body = _heading(title) + text.rstrip() + "\n"

        bundle = chapter_bundle(ch)
        order += 1
        fname = chapter_filename(order, ch)
        rel = f"{bundle}标书/{fname}"
        (out_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / rel).write_text(body, encoding="utf-8")
        produced_files[cid] = rel
        produced.append(cid)

        # 取材清单：逐槽位记录来自企业资信 / 项目数据 / 仍是占位
        slots = chapter_slots(ch)
        from_credit = [s for s in slots if s in credit_slots]
        placeholders = [s for s in slots if "【待" in str(context.get(s, "")) or s not in context]
        from_project = [s for s in slots if s not in from_credit and s not in placeholders]
        source_trace.append({
            "chapter": cid,
            "title": ch.get("title", ""),
            "file": rel,
            "chapter_type": ch.get("type", ""),
            "slots_total": len(slots),
            "from_credit": from_credit,
            "from_project_or_derived": from_project,
            "placeholders": placeholders,
            "template_checks": ch.get("checks", []),
            "scoring_items": [i.get("id") for i in (plan_ch or {}).get("scoring_items", [])],
            "scoring_points": (plan_ch or {}).get("total_points", 0),
        })

        # 残留槽位与待补收集
        for m in re.finditer(r"\{\{\s*([^{}]+?)\s*\}\}", text):
            residual.append(m.group(1))
        for m in re.finditer(r"【待补：([^】]+)】|【待招标文件确认】", text):
            residual.append(m.group(0))

    (out_dir / "00_数据上下文.json").write_text(
        json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "00_取材清单.json").write_text(
        json.dumps({
            "credit_source_files": (credit_data or {}).get("source_files", []),
            "credit_conflicts": (credit_data or {}).get("conflicts", []),
            "chapters": source_trace,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if plan_data is not None:
        (out_dir / "00_章节任务卡.json").write_text(
            json.dumps(plan_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    manifest_lines = [
        "# 生成清单",
        "",
        f"- 模版：{Path(args.template).name}",
        f"- 项目数据：{Path(args.project).name}",
        f"- 采购类型：{ptype or '未指定'}",
        "",
        "## 已产出章节（商务标书 / 技术标书）",
    ]
    for cid in produced:
        manifest_lines.append(f"- {cid} -> {produced_files[cid]}")
    manifest_lines += ["", "## 跳过章节（条件章）"]
    if skipped:
        for cid in skipped:
            manifest_lines.append(f"- {cid}（{by_id[cid].get('title', '')}）")
    else:
        manifest_lines.append("- 无")
    manifest_lines += ["", "## 待补清单（无企业资信库时的占位）"]
    pending = sorted(set(r for r in residual if r.startswith("【待补") or r.startswith("【待招标")))
    if pending:
        for p in pending:
            manifest_lines.append(f"- {p}")
    else:
        manifest_lines.append("- 无")
    remain_slots = sorted(set(r for r in residual if not r.startswith("【")))
    if remain_slots:
        manifest_lines += ["", "## 残留未填充槽位（需检查）"]
        for r in remain_slots:
            manifest_lines.append(f"- {r}")
    (out_dir / "00_生成清单.md").write_text("\n".join(manifest_lines), encoding="utf-8")

    # 隐私：生成后销毁输入的敏感数据文件
    destroyed = False
    if args.destroy_input:
        try:
            Path(args.project).unlink(missing_ok=True)
            destroyed = True
        except Exception:
            pass

    nb = sum(1 for c in produced if produced_files[c].startswith("商务"))
    nt = sum(1 for c in produced if produced_files[c].startswith("技术"))
    print(f"生成完成：{len(produced)} 章 -> {out_dir}（商务 {nb} 章 / 技术 {nt} 章）")
    print(f"跳过条件章：{skipped or '无'}")
    if remain_slots:
        print(f"残留未填充槽位：{remain_slots}")
    print(f"待补项：{len(pending)} 条（见 00_生成清单.md）")
    if destroyed:
        print(f"已销毁输入数据文件：{args.project}")


if __name__ == "__main__":
    main()
