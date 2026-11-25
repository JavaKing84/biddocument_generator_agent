# -*- coding: utf-8 -*-
"""填入版指引校验器（回档前标准化审核）— skills_a 配套脚本
用法：py validate_fill.py <填入版docx路径>
要求：与 build_fill_guide.py 放在同一目录（共享 FIELDS 配置）。

功能：
1. 逐格校验：必填非空、身份证18位、统一社会信用代码18位、手机号11位、报价为数字且≤控制价、
   日期格式、社保覆盖月份、技术参数限值、分项合计=总价小写；
2. 输出审核报告（控制台）；
3. 错误格标红（文字变红＋单元格红底），另存 <原名>_审核副本.docx，不覆盖用户原文件。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import build_fill_guide as cfg


# ---------- 读取配置 ----------
FIELDS = []  # (tag, label, hint, rule, kind, required, item_no, item_name)
for (nid, name, desc, fl) in cfg.ITEMS:
    for (label, tag, hint, rule, kind, required) in fl:
        FIELDS.append((tag, label, hint, rule, kind, required, nid, name))
BY_TAG = {f[0]: f for f in FIELDS}
N_REQ = sum(1 for f in FIELDS if f[5])
N_OPT = len(FIELDS) - N_REQ


def sdt_prop(sdt, name):
    sdtPr = sdt.find(qn("w:sdtPr"))
    if sdtPr is None:
        return None
    el = sdtPr.find(qn("w:" + name))
    return el.get(qn("w:val")) if el is not None else None


def sdt_text(sdt):
    return "".join(t.text or "" for t in sdt.iter(qn("w:t")))


def sdt_has_image(sdt):
    return any(True for _ in sdt.iter(qn("w:drawing"))) or any(True for _ in sdt.iter(qn("w:pict")))


def parse_number(s):
    s = (s or "").strip().replace(",", "").replace("，", "").replace("元", "").replace("¥", "").replace("￥", "").replace(" ", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*万", s)
    if m:
        return float(m.group(1)) * 10000.0
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


def check(rule, text, has_img, hint):
    """返回 (ok, errmsg)。text 为格内全部文字（未填时等于占位提示）。"""
    t = (text or "").strip()
    filled = (t != "" and t != hint.strip())
    if rule == "any":
        return True, ""
    if rule == "scan":
        if has_img or filled:
            return True, ""
        return False, "未粘贴扫描件"
    if not filled:
        return False, "未填写"
    if rule == "non_empty":
        return True, ""
    if rule == "credit_code":
        return (re.fullmatch(r"[0-9A-Z]{18}", t.upper()) is not None), "统一社会信用代码应为18位数字/大写字母（末位可为X）"
    if rule == "id_card":
        return (re.fullmatch(r"[0-9]{17}[0-9Xx]", t) is not None), "身份证号应为18位数字（末位可为X）"
    if rule == "mobile":
        return (re.fullmatch(r"1[0-9]{10}", t) is not None), "手机号应为11位数字且以1开头"
    if rule == "phone":
        digits = re.sub(r"\D", "", t)
        return (7 <= len(digits) <= 13), "联系电话格式有误（7~13位数字，可含区号与“-”）"
    if rule == "email":
        return ("@" in t and "." in t), "邮箱格式有误（须含@与.）"
    if rule in ("price_any", "price_le"):
        n = parse_number(t)
        if n is None:
            return False, "应填纯数字金额"
        if n < 0:
            return False, "金额不能为负数"
        if rule == "price_le" and n > cfg.PROJECT["ceiling_num"]:
            return False, "报价 %.2f 元超出控制价 %s" % (n, cfg.PROJECT["ceiling"])
        return True, ""
    m = re.match(r"num_lte:([\d.]+)", rule)
    if m:
        limit = float(m.group(1))
        n = parse_number(t)
        if n is None:
            return False, "应填纯数字"
        if n > limit:
            return False, "数值 %s 超过限值 %s（本项目要求≤%s）" % (t, limit, limit)
        return True, ""
    if rule == "date":
        ok = re.search(r"\d{4}\s*[年/\-\.]\s*\d{1,2}\s*[月/\-\.]\s*\d{1,2}", t) is not None
        return ok, "日期格式有误（如：2008年8月21日）"
    if rule == "months_2020":
        ok = ("2020" in t) and ("9" in t) and ("11" in t)
        return ok, "社保月份须覆盖2020年9月—11月"
    return True, ""


def mark_red(sdt):
    """错误格标红：格内文字变红，标签格与填写格底纹变浅红。"""
    for r in sdt.iter(qn("w:r")):
        rPr = r.find(qn("w:rPr"))
        if rPr is None:
            rPr = OxmlElement("w:rPr")
            r.insert(0, rPr)
        c = rPr.find(qn("w:color"))
        if c is None:
            c = OxmlElement("w:color")
            rPr.append(c)
        c.set(qn("w:val"), "FF0000")
    tc = sdt.getparent()
    if tc is not None and tc.tag == qn("w:tc"):
        tr = tc.getparent()
        if tr is not None and tr.tag == qn("w:tr"):
            label_tc = tr.find(qn("w:tc"))
            for _tc in (tc, label_tc):
                if _tc is None:
                    continue
                tcPr = _tc.find(qn("w:tcPr"))
                if tcPr is None:
                    tcPr = OxmlElement("w:tcPr")
                    _tc.insert(0, tcPr)
                shd = tcPr.find(qn("w:shd"))
                if shd is None:
                    shd = OxmlElement("w:shd")
                    tcPr.append(shd)
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:fill"), "FBD5D5")


def main():
    if len(sys.argv) < 2:
        print("用法：py validate_fill.py <填入版docx路径>")
        return 2
    path = sys.argv[1]
    if not os.path.isfile(path):
        print("文件不存在：", path)
        return 2
    doc = Document(path)
    tag2sdt = {}
    for sdt in doc.element.body.iter(qn("w:sdt")):
        tag = sdt_prop(sdt, "tag")
        if tag and tag in BY_TAG:
            tag2sdt[tag] = sdt

    errors = []  # (tag, item_no, item_name, label, msg)
    n_ok = 0
    for (tag, label, hint, rule, kind, required, nid, name) in FIELDS:
        sdt = tag2sdt.get(tag)
        if sdt is None:
            if required:
                errors.append((tag, nid, name, label, "【结构缺失】文档中找不到该填写格"))
            continue
        text = sdt_text(sdt)
        has_img = sdt_has_image(sdt)
        ok, msg = check(rule, text, has_img, hint)
        if ok:
            n_ok += 1
        elif (not required) and msg in ("未填写", "未粘贴扫描件"):
            n_ok += 1  # 选填格未填不报错
        else:
            errors.append((tag, nid, name, label, msg))

    # 交叉校验：分项合计 = 总价小写
    def _num(tag):
        sdt = tag2sdt.get(tag)
        return parse_number(sdt_text(sdt)) if sdt is not None else None

    total = _num("F07_02")
    parts = [_num(t) for t in ("F07_03", "F07_04", "F07_05")]
    if total is not None and all(p is not None for p in parts):
        if abs(sum(parts) - total) > 0.5:
            if "F07_02" not in [e[0] for e in errors]:
                errors.append(("F07_02", 7, "投标总报价", "投标总报价（小写·元）",
                               "分项报价合计 %.2f 元与总价小写 %.2f 元不一致，请核对" % (sum(parts), total)))

    # 标红并另存审核副本
    for (tag, nid, name, label, msg) in errors:
        sdt = tag2sdt.get(tag)
        if sdt is not None:
            mark_red(sdt)
    base, ext = os.path.splitext(path)
    copy_path = base + "_审核副本" + ext
    doc.save(copy_path)

    # ---------- 审核报告 ----------
    print("=" * 56)
    print("填入信息标准化审核报告")
    print("=" * 56)
    print("文件：%s" % path)
    print("填写格：共%d格（必填%d格、选填%d格）" % (len(FIELDS), N_REQ, N_OPT))
    print("通过：%d　错误/未填：%d" % (n_ok, len(errors)))
    if errors:
        print("-" * 56)
        print("错误清单（按第一部分顺序）")
        print("-" * 56)
        for (tag, nid, name, label, msg) in errors:
            sdt = tag2sdt.get(tag)
            cur = ""
            if sdt is not None:
                raw = sdt_text(sdt).strip()
                if raw and raw != BY_TAG[tag][2].strip():
                    cur = "（当前填写：%s）" % (raw[:30] + ("…" if len(raw) > 30 else ""))
            print("【%d】%s → %s：%s%s" % (nid, name, label, msg, cur))
    print("-" * 56)
    print("需人工核对（无法自动校验）")
    print("-" * 56)
    for t in [
        "· 投标总报价大写与小写是否一致",
        "· 扫描件内容真实性：社保缴纳单位名称与授权委托书姓名一致、证书有效期、公章等",
        "· 技术参数实测值与型式试验报告一致（未达优值按实测值填）",
    ]:
        print(t)
    print("-" * 56)
    if errors:
        print("审核结论：未通过（%d 项问题）。请修改后保存，再告诉 AI“已填写完成”。" % len(errors))
        print("RESULT: FAIL %d" % len(errors))
    else:
        print("审核结论：全部通过。可以开始回填标书。")
        print("RESULT: PASS")
    print("审核副本（错误项已标红）：%s" % copy_path)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
