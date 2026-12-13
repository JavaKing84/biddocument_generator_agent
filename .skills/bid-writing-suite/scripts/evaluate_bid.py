"""按三份学习样本的通用规则评估生成模板，不评价投标合规。"""

import argparse
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", required=True, type=Path)
    parser.add_argument("--rendered-pdf", type=Path)
    parser.add_argument("--visual-pass", action="store_true", help="仅在实际抽页人工检查通过后使用")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    outdir = args.outdir.resolve()
    report = load(outdir / "generation_report.json")
    req = load(outdir / "requirements.json")
    gap_payload = load(outdir / "gaps.json")
    gaps = gap_payload["gaps"]
    val = report["validation"]
    counts = report["counts"]
    nav = report["navigation"]
    checks = []

    def add(dimension, name, earned, possible, evidence):
        checks.append({"dimension": dimension, "check": name, "earned": earned,
                       "possible": possible, "evidence": evidence})

    texts = [b.get("fixed_text", "") for b in req.get("blocks", [])]
    all_text = "\n".join(texts)
    has_cover = "投标文件" in all_text[:2000]
    add("A", "封面保留", 2 if has_cover else 0, 2, "源正文前部含投标文件封面")
    add("A", "响应文件索引", 3 if nav.get("index_title") == "响应文件索引表" else 0, 3,
        "只有响应格式时不冒充评审因素")
    add("A", "真实目录域", 3 if val.get("toc_field_present") else 0, 3, "TOC域")
    add("A", "原章节覆盖", 4 if counts.get("section_headers", 0) >= 11 else 0, 4,
        f"正文标题{counts.get('section_headers')}个")
    categories = {
        "报价": r"报价表|投标报价",
        "商务": r"投标函|商务|资格审查",
        "技术": r"技术性能|技术支持|技术服务",
        "其他": r"其他资料|其他材料",
    }
    for name, pattern in categories.items():
        found = bool(re.search(pattern, all_text))
        add("A", f"{name}组成", 1.5 if found else 0, 1.5, "当前原文章节" if found else "未识别")
    add("A", "最终PAGEREF导航", 2 if val.get("index_pageref_consistent") else 0, 2,
        f"{nav.get('index_pageref_fields')}个页码引用")

    add("B", "固定文字序列", 5 if val.get("fixed_text_sequence_preserved") else 0, 5,
        f"固定文本{val.get('fixed_text_item_count')}项")
    add("B", "原表逐表保留", 5 if val.get("original_tables_preserved") else 0, 5,
        f"原表{counts.get('source_tables')}张")
    add("B", "分节保留", 2 if val.get("section_count_preserved") else 0, 2,
        f"分节{counts.get('source_sections')}个")
    anomalies = report.get("numbering_anomalies_preserved") or []
    add("B", "编号与异常不擅改", 3 if anomalies else 1, 3,
        f"记录异常{len(anomalies)}项；无异常时仅得基础分")
    add("B", "连续PAGE域", 2 if val.get("all_footer_parts_have_page") else 0, 2, "全部页脚")
    add("B", "无旧模板污染", 3 if val.get("legacy_template_content_absent") else 0, 3,
        "未混入7×24等无来源参数")

    add("C", "来源块与哈希", 3 if req.get("source_sha256") and req.get("blocks") else 0, 3,
        f"源块{len(req.get('blocks', []))}个")
    input_types = {g.get("input_type") for g in gaps}
    type_count = len(input_types)
    type_score = 4 if type_count >= 5 else 2 if type_count >= 3 else 0
    add("C", "输入类型覆盖", type_score, 4, "、".join(sorted(filter(None, input_types))))
    narrative = ("技术性能", "技术支持", "技术服务")
    narrative_hit = sum(any(n in g.get("chapter", "") for g in gaps) for n in narrative)
    add("C", "空叙述章标缺", narrative_hit, 3, f"识别{narrative_hit}/3类技术章")
    unknown_tables = [g for g in gaps if "正式表式" in g.get("missing", "")]
    add("C", "未知表体不猜表", 3 if unknown_tables else 0, 3, f"正式表式缺项{len(unknown_tables)}项")
    evidence = [g for g in gaps if re.search(r"身份证|付款凭证|证明材料|技术支持资料|扫描件|截图", g.get("missing", ""))]
    add("C", "证据输入槽", 3 if len(evidence) >= 3 else len(evidence), 3, f"证据相关缺项{len(evidence)}项")
    dynamic_marked = len(gaps) > 0 and val.get("legacy_template_content_absent")
    add("C", "动态事实不编造", 4 if dynamic_marked else 0, 4,
        f"动态缺项{len(gaps)}项，未写入旧模板事实")

    word_report_ok = report.get("word_report_validation", {}).get("word_report_each_gap_listed_once")
    add("D", "JSON与Word缺项表", 3 if word_report_ok and (outdir / "缺项清单.docx").is_file() else 0, 3,
        "缺项表逐项且仅一次")
    add("D", "正文双向一致", 4 if val.get("gap_ids_bidirectional_consistent") else 0, 4,
        "Gnnn双向校验")
    required = ("id", "chapter", "location", "missing", "purpose", "basis", "input_type",
                "reason", "owner", "action", "priority", "status", "marker")
    fields_ok = all(all(g.get(k) not in (None, "") for k in required) for g in gaps)
    add("D", "缺项字段完整", 3 if fields_ok else 0, 3, "13个必填字段")
    add("D", "黄色正文短标", 2 if val.get("all_markers_yellow") else 0, 2, "全部标记黄色")
    classifications = {g.get("priority") for g in gaps} & {"P0", "P1", "P2", "PC"}
    states = {g.get("status") for g in gaps}
    add("D", "分类分级", 3 if len(classifications) >= 2 and states <= {"待补", "待核"} else 1, 3,
        f"优先级{'/'.join(sorted(classifications))}；状态{'/'.join(sorted(states))}")

    add("E", "输入SHA-256", 3 if len(report.get("source_sha256", "")) == 64 else 0, 3,
        report.get("source_sha256", ""))
    trace_ok = all(g.get("requirement_id") and g.get("slot_keys") for g in gaps)
    add("E", "要求与槽位追溯", 3 if trace_ok else 0, 3, "Rnnn与P/T.Snn")
    add("E", "原件对象计数", 2 if counts.get("source_tables") == val.get("original_table_count") else 0, 2,
        "表格与分节计数")
    add("E", "DOCX与ZIP完整", 2 if val.get("docx_reopened") and val.get("zip_integrity") else 0, 2,
        "重开和ZIP检查")
    add("E", "缺项表编号唯一", 2 if word_report_ok else 0, 2, "Word表每项一次")
    add("E", "标记文本一致", 1 if val.get("marker_text_mismatches") == [] else 0, 1,
        "JSON与正文标记一致")
    add("E", "标记出现次数一致", 1 if val.get("marker_occurrences_consistent") else 0, 1,
        "同一表格行多处引用按预期出现")
    add("E", "书签与索引一致", 1 if val.get("heading_bookmarks_consistent") else 0, 1,
        "正文锚点与PAGEREF一致")

    pdf_ok = bool(args.rendered_pdf and args.rendered_pdf.is_file() and args.rendered_pdf.stat().st_size > 0)
    add("F", "PDF实际渲染", 3 if pdf_ok else 0, 3,
        str(args.rendered_pdf) if pdf_ok else "未提供有效渲染PDF")
    navigation_path = outdir / "navigation_finalization.json"
    navigation = load(navigation_path) if navigation_path.is_file() else {}
    has_source_index = navigation.get("has_source_index", navigation.get("index_count", 0) > 0)
    index_ok = (
        navigation.get("heading_count") == navigation.get("index_count")
        and navigation.get("index_values") == navigation.get("expected_index_values")
    ) if has_source_index else True
    static_nav_ok = bool(
        pdf_ok
        and navigation.get("ok")
        and navigation.get("missing_headings") == []
        and index_ok
    )
    add("F", "实测PDF静态目录与索引页码", 4 if static_nav_ok else 0, 4,
        f"已定位并写入{navigation.get('heading_count', 0)}个标题页码" if static_nav_ok
        else "缺少经实际PDF定位且校验一致的静态导航")
    add("F", "人工抽页视觉检查", 3 if args.visual_pass and pdf_ok else 0, 3,
        "人工确认" if args.visual_pass and pdf_ok else "未确认，不默认给分")

    dimensions = {}
    for item in checks:
        dimensions.setdefault(item["dimension"], {"earned": 0, "possible": 0})
        dimensions[item["dimension"]]["earned"] += item["earned"]
        dimensions[item["dimension"]]["possible"] += item["possible"]
    score = sum(v["earned"] for v in dimensions.values())
    hard_gates = {
        "固定文字序列保留": bool(val.get("fixed_text_sequence_preserved")),
        "原表保留": bool(val.get("original_tables_preserved")),
        "缺项双向一致": bool(val.get("gap_ids_bidirectional_consistent")),
        "无旧模板污染": bool(val.get("legacy_template_content_absent")),
    }
    result = {
        "score": round(score, 1),
        "target": 90,
        "target_met": score >= 90 and dimensions["F"]["earned"] >= 7 and all(hard_gates.values()),
        "scope": "仅衡量通用模板能力，不代表企业资料完整、投标合规或中标概率",
        "dimensions": dimensions,
        "hard_gates": hard_gates,
        "checks": checks,
        "remaining_gaps": [c for c in checks if c["earned"] < c["possible"]],
    }
    destination = args.out or outdir / "通用能力评分.json"
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"score": result["score"], "target_met": result["target_met"],
                      "dimensions": dimensions, "out": str(destination)}, ensure_ascii=False, indent=2))
    return 0 if result["target_met"] else 3


if __name__ == "__main__":
    sys.exit(main())
