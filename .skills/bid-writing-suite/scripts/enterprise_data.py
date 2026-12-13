# -*- coding: utf-8 -*-
"""企业基础数据加载与标签映射。

原则：
- 只回填企业数据库中 status=confirmed 且有明确取值的稳定信息；
- 没有值的字段不猜、不补，仍由缺项清单提示；
- 招标人、项目名称、报价、交货期、保证金、委托代理人、制造商、签字盖章、日期
  等本次招标动态项不在企业库映射范围内，保持缺项；
- 同一字段在 catalog 与 facts 中冲突时，以 catalog（受治理字典）为准，并记录冲突待人工核对。
"""

import json
import os
import re
from pathlib import Path

try:
    import yaml
except Exception:  # pragma: no cover - 运行环境已装 PyYAML
    yaml = None


# catalog/facts 中可能出现的字段别名 → 规范化字段
CANON_ALIASES = {
    "company.name": ["company.name"],
    "company.legal_person": ["company.legal_person", "legal_representative.name"],
    "company.legal_rep_title": ["company.legal_rep_title", "legal_representative.position"],
    "company.credit_code": ["company.credit_code"],
    "company.registered_capital": ["company.registered_capital"],
    "company.established": ["company.established", "company.established_date"],
    "company.address": ["company.address"],
    "company.company_type": ["company.type", "company.company_type"],
    "company.reg_authority": ["company.registration_authority", "company.reg_authority"],
}

# 槽位标签关键词 → 规范化字段；顺序即优先级（先匹配先生效）
LABEL_RULES = [
    (("统一社会信用代码", "统一信用代码", "信用代码"), "company.credit_code"),
    (("投标人名称", "投标单位名称", "投标人全称", "供应商名称", "供应商全称", "单位名称", "投标人", "供应商"), "company.name"),
    (("法定代表人姓名", "法人姓名", "法定代表人", "单位负责人姓名", "单位负责人"), "company.legal_person"),
    (("法定代表人职务", "法人职务", "职务"), "company.legal_rep_title"),
    (("注册资金", "注册资本"), "company.registered_capital"),
    (("成立时间", "成立日期"), "company.established"),
    (("注册地址", "单位地址", "地址"), "company.address"),
    (("企业类型", "公司类型", "单位类型"), "company.company_type"),
    (("登记机关", "注册机关", "登记管理机关"), "company.reg_authority"),
]

HONOR_LABELS = ("企业荣誉", "荣誉", "企业资质", "资质证书", "企业资质证书", "企业简介")

NEVER_FILL = ("招标人", "项目名称", "招标项目", "报价", "交货", "保证金", "委托代理人",
              "制造商", "身份证", "性别", "年龄", "联合体", "成员单位", "签字", "盖章",
              "日期", "电话", "传真", "网址", "邮编", "联系人", "营业额", "银行账号",
              "开户银行")


def _match_field(normalized):
    """在 LABEL_RULES 中选取匹配到的最长关键词对应的字段，避免短词抢占（如
    “法定代表人”抢走“法定代表人职务”、“投标人”抢走“投标人单位地址”）。"""
    best = None  # (keyword_length, -rule_index)
    for index, (keywords, field) in enumerate(LABEL_RULES):
        for keyword in keywords:
            if keyword and keyword in normalized:
                candidate = (len(keyword), -index, field)
                if best is None or candidate > best:
                    best = candidate
    return best[2] if best else None


def _norm(text):
    return re.sub(r"\s+", "", text or "")


def discover_candidates(explicit=None):
    """按优先级返回可能的企业数据文件路径。"""
    files = []
    if explicit:
        p = Path(explicit).resolve()
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            for rel in ("enterprise_catalog.yaml", "enterprise_facts.json",
                        "catalog/enterprise_catalog.yaml", "work/enterprise_facts.json"):
                f = p / rel
                if f.is_file():
                    files.append(f)
            # 实际资料常放在子目录（如 _catalog/ 或 <企业名>/），做有限深度发现
            if not files:
                for pattern in ("**/enterprise_catalog.yaml", "**/enterprise_facts.json"):
                    files.extend(sorted(p.glob(pattern))[:20])
    # 默认以启动命令时的工作区为根；便携包和其他 Agent 平台不得依赖原项目绝对路径。
    root = Path(os.environ.get("BID_WORKSPACE", os.getcwd())).expanduser().resolve()
    # 1) 正式企业库目录
    base = root / "data_workspace" / "enterprise_credit_data"
    for pattern in ("**/enterprise_catalog.yaml", "**/enterprise_facts.json"):
        files.extend(sorted(base.glob(pattern)))
    # 2) 各项目工作目录下已建字典/事实
    work = root / "data_workspace" / "project_work_data"
    if work.is_dir():
        for pattern in ("*/work/catalog/enterprise_catalog.yaml", "*/work/enterprise_facts.json"):
            files.extend(sorted(work.glob(pattern)))
    # 去重并按修改时间倒序（新的优先）
    seen = set()
    ordered = []
    for f in sorted(files, key=lambda x: x.stat().st_mtime if x.exists() else 0, reverse=True):
        if f not in seen:
            seen.add(f)
            ordered.append(f)
    return ordered


def _read_catalog(path):
    if yaml is None:
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
    out = {}
    for item in data.get("items") or []:
        if not isinstance(item, dict):
            continue
        if item.get("status") not in (None, "confirmed"):
            continue
        value = item.get("value")
        if value in (None, ""):
            continue
        for canon, aliases in CANON_ALIASES.items():
            if item.get("id") in aliases:
                out[canon] = str(value).strip()
                break
    quals = []
    # 数据源/来源证明文件与分组标题不是“资质/荣誉”，不得写入标书正文。
    qual_exclude = (
        "国家企业信用信息公示系统", "信用中国", "裁判文书", "执行信息公开", "军队采购",
        "云梦泽", "知识产权数据统计", "经营业绩", "财务与审计", "供应商基本情况",
        "企业资质与证书", "企业奖项与证书", "人员资质与承诺书", "credit_file_links",
    )
    for item in data.get("items") or []:
        if isinstance(item, dict) and item.get("status") == "confirmed" and item.get("value") in (None, ""):
            name = str(item.get("title") or item.get("id") or "").strip()
            if not name or name.startswith(("company.", "legal_representative.")):
                continue
            if "示例" in name or any(x in name for x in qual_exclude):
                continue
            quals.append(name)
    return out, quals


def _read_facts(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    c = data.get("company") or data
    pairs = {
        "company.name": c.get("name"),
        "company.credit_code": c.get("credit_code"),
        "company.address": c.get("address"),
        "company.legal_person": c.get("legal_rep") or c.get("legal_person"),
        "company.legal_rep_title": c.get("legal_rep_title"),
        "company.registered_capital": c.get("registered_capital"),
        "company.established": c.get("established") or c.get("established_date"),
        "company.reg_authority": c.get("reg_authority") or c.get("registration_authority"),
        "company.company_type": c.get("company_type") or c.get("type"),
    }
    vals = {k: str(v).strip() for k, v in pairs.items() if v not in (None, "")}
    quals = [str(x).strip() for x in (data.get("qualification_summary") or []) if str(x).strip()]
    return vals, quals


def load(explicit=None):
    """返回 dict：values, qualifications, source_files, conflicts.

    扫描全部候选来源：同一字段首值优先（修改时间最新的来源优先），后续来源仅用于
    补充缺失字段与检测冲突；冲突不静默覆盖，必须记录并提示用户人工裁决。
    """
    values = {}
    value_sources = {}
    quals = []
    sources = []
    conflicts = []
    for path in discover_candidates(explicit):
        try:
            if path.suffix.lower() in (".yaml", ".yml"):
                got, got_quals = _read_catalog(path)
            else:
                got, got_quals = _read_facts(path)
        except Exception:
            continue
        if not got and not got_quals:
            continue
        src = str(path)
        if src not in sources:
            sources.append(src)
        for field, value in got.items():
            old = values.get(field)
            if old is None:
                values[field] = value
                value_sources[field] = src
            elif old != value:
                conflicts.append({
                    "field": field,
                    "kept": old, "kept_source": value_sources.get(field),
                    "rejected": value, "rejected_source": src,
                })
        for q in got_quals:
            if q not in quals:
                quals.append(q)
    return {"values": values, "qualifications": quals, "source_files": sources, "conflicts": conflicts}


def value_for_label(label, section_path=""):
    """根据槽位标签返回 (value, canonical_field)；无匹配或无值返回 (None, None)。"""
    normalized = _norm(label)
    if "招标人" in normalized or any(never in normalized for never in NEVER_FILL):
        return None, None
    field = _match_field(normalized)
    return (None, field) if field else (None, None)  # 调用方用 lookup 取值


def lookup(data, field):
    return data["values"].get(field)


def honors_text(data):
    return "；".join(data["qualifications"]) if data.get("qualifications") else ""


def probe_inline_field(label):
    """识别 inline 标签对应的规范化字段（不要求数据库有值）。无映射返回 None。"""
    normalized = _norm(label)
    if "招标人" in normalized or any(n in normalized for n in NEVER_FILL):
        return None
    field = _match_field(normalized)
    if field:
        return field
    if any(h in normalized for h in HONOR_LABELS):
        return "qualifications"
    return None


def probe_table_field(cell_text, row_text=""):
    """识别表格标签单元格对应的规范化字段（不要求数据库有值）。"""
    normalized = _norm(cell_text)
    row_norm = _norm(row_text)
    if "法定代表人" in row_norm or "单位负责人" in row_norm:
        if normalized in ("姓名", "法定代表人姓名"):
            return "company.legal_person"
        if normalized in ("职务", "法定代表人职务"):
            return "company.legal_rep_title"
    return probe_inline_field(cell_text)


def fill_for_inline_label(data, label, section_path=""):
    """inline 槽位回填入口：返回 (value, field) 或 (None, None)。"""
    normalized = _norm(label)
    # 荣誉/资质文字段
    if any(h in normalized for h in HONOR_LABELS) and not any(n in normalized for n in NEVER_FILL):
        text = honors_text(data)
        if text:
            return text, "qualifications"
    _, field = value_for_label(label, section_path)
    if field:
        value = lookup(data, field)
        if value:
            return value, field
    return None, None


def fill_for_table_label(data, cell_text, row_text="", section_path=""):
    """表格单元格回填入口：标签单元格 → 其右侧值单元格应填的 (value, field)。"""
    normalized = _norm(cell_text)
    row_norm = _norm(row_text)
    # 法定代表人行里的“姓名/职务”
    if "法定代表人" in row_norm or "单位负责人" in row_norm:
        if normalized in ("姓名", "法定代表人姓名"):
            v = lookup(data, "company.legal_person")
            return (v, "company.legal_person") if v else (None, None)
        if normalized in ("职务", "法定代表人职务"):
            v = lookup(data, "company.legal_rep_title")
            return (v, "company.legal_rep_title") if v else (None, None)
    _, field = value_for_label(cell_text, section_path)
    if field:
        value = lookup(data, field)
        if value:
            return value, field
    return None, None
