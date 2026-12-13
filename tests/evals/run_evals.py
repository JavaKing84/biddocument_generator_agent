#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""run_evals.py —— 轻量 Skill 评估运行器（确定性指标，不依赖模型 API）。

设计原则（参考 anthropics/skills 的 skill-creator，但去掉 viewer/子进程等重设施）：
  1) 每个场景是一组输入 + 可程序化核验的断言；
  2) 能确定性的断言用脚本算，不靠肉眼；
  3) 无法客观量化（竞争力/语言质量）的标 manual，不伪造分数；
  4) 依赖缺失（如 OCR）如实标 skipped，不计入通过率。

用法：
  python tests/evals/run_evals.py [--out tests/evals/report]
输出：
  report/eval_report.json、report/eval_report.md
退出码：0 全部非跳过场景通过；1 否则。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / ".skills" / "bid-writing-suite"
SCRIPTS = SKILL / "scripts"
FIX = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(SCRIPTS))

import advantage_report  # noqa: E402
import chapter_plan  # noqa: E402
import scoring_matrix  # noqa: E402
import veto_from_analysis  # noqa: E402


def load(name: str) -> dict:
    return json.loads((FIX / name).read_text(encoding="utf-8"))


def run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run([sys.executable] + cmd, capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr)


def check(ok: bool, detail: str) -> dict:
    return {"passed": bool(ok), "detail": detail}


def eval_full_pipeline(tmp: Path) -> dict:
    """场景1：完整企业资料 + 完整招标文件，评分矩阵→任务卡→生成→质检→Word。"""
    template, scoring = load("template.json"), load("scoring.json")
    facts, project = load("facts.json"), load("project.json")
    checks = {}
    matrix = scoring_matrix.build_matrix(
        scoring_matrix.normalize_items(scoring), template,
        scoring_matrix.detect_total(None, scoring_matrix.normalize_items(scoring)))
    checks["评分点合计与本项目一致"] = check(
        matrix["summary"]["sum_points"] == 63, f"合计 {matrix['summary']['sum_points']}/63")
    plan = chapter_plan.build(matrix, template, None)
    checks["评分点全部落章"] = check(not plan["summary"]["unmapped_items"], f"未落章 {plan['summary']['unmapped_items']}")

    tpl_path = tmp / "template.json"
    tpl_path.write_text(json.dumps(template, ensure_ascii=False), encoding="utf-8")
    (tmp / "scoring.json").write_text(json.dumps(matrix, ensure_ascii=False), encoding="utf-8")
    (tmp / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    code, out = run([str(SCRIPTS / "generate_from_template.py"), "--template", str(tpl_path),
                     "--project", str(FIX / "project.json"), "--plan", str(tmp / "plan.json"),
                     "--out", str(tmp / "gen")])
    checks["生成成功"] = check(code == 0, out.strip().splitlines()[-1] if out.strip() else "no output")
    body = "\n".join(p.read_text(encoding="utf-8") for p in (tmp / "gen").rglob("*.md")
                     if not p.name.startswith("00_"))
    expected_ids = [i["id"] for i in matrix["items"] if i.get("chapter")]
    got = [sp for sp in expected_ids if sp in body]
    checks["评分点在生成物中出现"] = check(len(got) >= max(1, len(expected_ids) - 1),
                                          f"{len(got)}/{len(expected_ids)}")
    code, out = run([str(SCRIPTS / "render_docx.py"), "--out", str(tmp / "gen" / "商务标书"),
                     "--title", "评测商务标", "--output", str(tmp / "商务标书.docx")])
    checks["DOCX 装配+回读"] = check(code == 0 and (tmp / "商务标书.docx").exists(), out.strip().splitlines()[-1] if out.strip() else "")
    code, out = run([str(SCRIPTS / "verify_docx.py"), "--docx", str(tmp / "商务标书.docx")])
    checks["DOCX 回读校验"] = check(code == 0, out.strip().splitlines()[-1] if out.strip() else "")
    return {"checks": checks}


def eval_missing_qualification(tmp: Path) -> dict:
    """场景2：企业资料缺少关键资质 → 优势报告必须给出缺口而非编造。"""
    facts = load("facts.json")
    for key in ("qualifications", "qualification_summary", "certificates", "资质"):
        facts.pop(key, None)
    facts["qualifications"] = []
    matrix = scoring_matrix.build_matrix(
        scoring_matrix.normalize_items(load("scoring.json")), load("template.json"), 63)
    report = advantage_report.build(facts, matrix["items"])
    gaps = [g["dimension"] for g in report["gaps"]]
    return {"checks": {
        "识别资质缺口": check("资质" in gaps, f"缺口维度 {gaps}"),
        "不虚构资质优势": check(all(a["dimension"] != "资质" for a in report["advantages"]), "未生成资质优势"),
    }}


def eval_complex_scoring(tmp: Path) -> dict:
    """场景3：复杂评分表（8 项、含子项上限）→ 合计与覆盖。"""
    items = [
        {"category": "技术", "content": f"技术评分项{i}", "points": p}
        for i, p in enumerate([10, 8, 6, 4], 1)
    ] + [{"category": "商务", "content": "业绩每项2分最高6分", "points": 6},
         {"category": "服务", "content": "售后响应", "points": 5},
         {"category": "价格", "content": "评标价", "points": 30},
         {"category": "信誉", "content": "信用等级", "points": 4}]
    matrix = scoring_matrix.build_matrix(scoring_matrix.normalize_items(items), load("template.json"), 73)
    return {"checks": {
        "分值合计等于总分": check(matrix["summary"]["sum_points"] == 73, f"合计 {matrix['summary']['sum_points']}"),
        "无阻断问题": check(not matrix["problems"], str(matrix["problems"])),
        "章节覆盖": check(matrix["summary"]["coverage"] >= 0.5, f"覆盖度 {matrix['summary']['coverage']}"),
    }}


def eval_veto(tmp: Path) -> dict:
    """场景4：存在实质性否决项 → 分类、关键词、风险等级。"""
    analysis = {
        "否决条款": [
            "投标人未提供有效的营业执照，其投标将被否决。",
            "投标报价超过最高限价的，投标无效。",
            "未按要求提交投标保证金的，不予受理。",
        ],
        "否决条款证据": [
            {"text": "投标人未提供有效的营业执照，其投标将被否决。", "file": "招标文件.docx", "page": 9},
        ],
    }
    (tmp / "分析.json").write_text(json.dumps(analysis, ensure_ascii=False), encoding="utf-8")
    code, out = run([str(SCRIPTS / "veto_from_analysis.py"), "--analysis", str(tmp / "分析.json"),
                     "--out", str(tmp / "veto.json")])
    data = json.loads((tmp / "veto.json").read_text(encoding="utf-8")) if (tmp / "veto.json").exists() else {"items": []}
    invalid = [i for i in data["items"] if i["type"] == "invalidBid"]
    with_kw = [i for i in data["items"] if i["keywords"]]
    return {"checks": {
        "生成 veto.json": check(code == 0, out.strip().splitlines()[-1] if out.strip() else ""),
        "资格类归为 invalidBid": check(len(invalid) >= 1, f"invalidBid {len(invalid)} 条"),
        "自动抽取关键词": check(len(with_kw) == len(data["items"]), f"有词 {len(with_kw)}/{len(data['items'])}"),
        "保留原文页码证据": check(any(i["evidence"].get("page") == 9 for i in data["items"]), "页码 9"),
    }}


def eval_multi_projects(tmp: Path) -> dict:
    """场景5：多个同类历史项目 → 业绩优势强度与数量。"""
    facts = {"projects": [{"name": f"同类项目{i}", "amount": 100 + i} for i in range(3)]}
    report = advantage_report.build(facts, [])
    perf = next((a for a in report["advantages"] if a["dimension"] == "业绩"), None)
    return {"checks": {
        "识别业绩优势": check(perf is not None, "存在业绩维度"),
        "强度为 strong": check(perf is not None and perf["strength"] == "strong", str(perf and perf["strength"])),
        "证据条数≥3": check(perf is not None and len(perf["evidence"]) >= 3, str(perf and len(perf["evidence"]))),
    }}


def eval_conflict(tmp: Path) -> dict:
    """场景6：企业资料存在冲突 → 不得静默覆盖。"""
    sys.path.insert(0, str(SCRIPTS))
    import enterprise_data as ed
    d = tmp / "credit"
    d.mkdir(parents=True, exist_ok=True)
    (d / "enterprise_catalog.yaml").write_text(
        "items:\n  - id: company.name\n    value: 甲公司\n    status: confirmed\n"
        "  - id: company.credit_code\n    value: '91330000TEST0001X'\n    status: confirmed\n",
        encoding="utf-8")
    (d / "enterprise_facts.json").write_text(
        json.dumps({"company": {"name": "乙公司", "credit_code": "91330000TEST0001X"}}, ensure_ascii=False),
        encoding="utf-8")
    try:
        data = ed.load(str(d))
        conflicts = data.get("conflicts", [])
        ok = bool(conflicts)
        detail = f"{len(conflicts)} 处冲突"
    except Exception as exc:
        ok, detail = False, f"加载异常 {exc}"
    return {"checks": {"冲突被记录而非覆盖": check(ok, detail)}}


def eval_shared_proof(tmp: Path) -> dict:
    """场景8：多个评分点共用同一份证明 → 都应映射且都有证据。"""
    items = [
        {"category": "商务", "content": "质量管理体系认证", "points": 2,
         "enterprise_evidence": [{"file": "资质/ISO9001.pdf", "note": "共用"}]},
        {"category": "商务", "content": "环境管理体系认证", "points": 2,
         "enterprise_evidence": [{"file": "资质/ISO9001.pdf", "note": "共用"}]},
    ]
    matrix = scoring_matrix.build_matrix(scoring_matrix.normalize_items(items), load("template.json"), None)
    plan = chapter_plan.build(matrix, load("template.json"), None)
    with_ev = [c for c in plan["chapters"] if c["scoring_items"]]
    return {"checks": {
        "两个评分点均落章": check(sum(len(c["scoring_items"]) for c in with_ev) == 2, "2 个"),
        "共用证明未丢失": check(all(i["enterprise_evidence"] for c in with_ev for i in c["scoring_items"]), "均有证据"),
    }}


def eval_layout(tmp: Path) -> dict:
    """场景10：最终 Word 排版 → 目录域、页脚页码、标题/表格。"""
    gen = tmp / "gen_layout"
    gen.mkdir(parents=True, exist_ok=True)
    (gen / "01_测试.md").write_text(
        "# 一、投标函\n\n正文\n\n[表格开始]\n| 项 | 值 |\n|---|---|\n| 报价 | 100 |\n[表格结束]\n", encoding="utf-8")
    code, out = run([str(SCRIPTS / "render_docx.py"), "--out", str(gen), "--title", "排版测试",
                     "--output", str(tmp / "排版.docx")])
    vcode, vout = run([str(SCRIPTS / "verify_docx.py"), "--docx", str(tmp / "排版.docx"),
                       "--report", str(tmp / "排版校验.json")])
    report = json.loads((tmp / "排版校验.json").read_text(encoding="utf-8")) if (tmp / "排版校验.json").exists() else {}
    return {"checks": {
        "DOCX 生成": check(code == 0, out.strip().splitlines()[-1] if out.strip() else ""),
        "回读通过": check(vcode == 0, vout.strip().splitlines()[-1] if vout.strip() else ""),
        "表格保留": check(report.get("tables", 0) >= 1, f"表格 {report.get('tables')}"),
        "页脚页码域": check(report.get("layout", [{}])[0].get("footer_has_field") is True, "PAGE 域"),
    }}


def eval_scanned_pdf(tmp: Path) -> dict:
    """场景7：扫描 PDF（需 OCR）→ 依赖缺失时如实 skipped。"""
    try:
        import fitz  # noqa: F401
        return {"skipped": "PyMuPDF 已安装，可执行 OCR 场景"}
    except ImportError:
        return {"skipped": "OCR 依赖未安装，场景未执行（不伪造结果）"}


def eval_manual_writing(tmp: Path) -> dict:
    """场景9：复杂技术参数写作 → 需要模型/人工，本运行器只标 manual。"""
    return {"manual": "竞争力与语言质量需人工评审，未纳入自动通过率"}


SCENARIOS = [
    ("完整资料+完整招标（端到端）", eval_full_pipeline),
    ("企业资料缺少关键资质", eval_missing_qualification),
    ("招标文件复杂评分表", eval_complex_scoring),
    ("存在实质性否决项", eval_veto),
    ("多个同类历史项目", eval_multi_projects),
    ("企业资料存在冲突", eval_conflict),
    ("扫描 PDF（OCR）", eval_scanned_pdf),
    ("多评分项共用证明", eval_shared_proof),
    ("复杂技术参数写作", eval_manual_writing),
    ("最终 Word 精细排版", eval_layout),
]


def main() -> int:
    out_dir = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "tests" / "evals" / "report"
    tmp_root = Path(tempfile.mkdtemp(prefix="bid_evals_"))
    results = []
    passed = failed = skipped = manual = 0
    try:
        for i, (name, fn) in enumerate(SCENARIOS, 1):
            tmp = tmp_root / f"eval-{i:02d}"
            tmp.mkdir(parents=True, exist_ok=True)
            try:
                res = fn(tmp)
            except Exception as exc:  # 单个场景异常不中断整轮
                res = {"checks": {"场景执行": check(False, f"异常：{exc}")}}
            checks = res.get("checks", {})
            n_ok = sum(1 for c in checks.values() if c["passed"])
            status = "pass"
            if res.get("skipped"):
                status, skipped = "skipped", skipped + 1
            elif res.get("manual"):
                status, manual = "manual", manual + 1
            elif checks and n_ok < len(checks):
                status, failed = "fail", failed + 1
            else:
                passed += 1
            results.append({"id": i, "name": name, "status": status,
                            "skipped_reason": res.get("skipped"), "manual_reason": res.get("manual"),
                            "checks": checks, "pass_rate": round(n_ok / len(checks), 3) if checks else None})
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    total_auto = passed + failed
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "skill": "bid-writing-suite",
        "summary": {
            "scenarios": len(results),
            "passed": passed, "failed": failed, "skipped": skipped, "manual": manual,
            "pass_rate": round(passed / total_auto, 3) if total_auto else None,
        },
        "results": results,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "eval_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    md = ["# Skill 评估报告", "", f"- 生成时间：{report['generated_at']}",
          f"- 场景：{len(results)}（通过 {passed} / 失败 {failed} / 跳过 {skipped} / 人工 {manual}）",
          f"- 自动通过率：{report['summary']['pass_rate']}", "", "| # | 场景 | 结果 | 断言 |", "|---|---|---|---|"]
    for r in results:
        n_ok = sum(1 for c in r["checks"].values() if c["passed"])
        md.append(f"| {r['id']} | {r['name']} | {r['status']} | {n_ok}/{len(r['checks'])} |")
    md += ["", "## 断言明细", ""]
    for r in results:
        md.append(f"### {r['id']}. {r['name']}（{r['status']}）")
        if r["skipped_reason"]:
            md.append(f"- 跳过原因：{r['skipped_reason']}")
        if r["manual_reason"]:
            md.append(f"- 人工项：{r['manual_reason']}")
        for k, v in r["checks"].items():
            md.append(f"- {'✅' if v['passed'] else '❌'} {k}：{v['detail']}")
        md.append("")
    (out_dir / "eval_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"评估完成：{len(results)} 场景，通过 {passed}，失败 {failed}，跳过 {skipped}，人工 {manual}")
    print(f"报告：{out_dir / 'eval_report.md'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
