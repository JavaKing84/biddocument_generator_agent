# -*- coding: utf-8 -*-
"""缺失项与填写指引（填入回档模式）生成器 — skills_a 配套脚本
用法：复制本脚本，只修改下方 PROJECT 配置区，运行：py build_fill_guide.py
依赖：python-docx

v3.1 强化（2026-11-22 用户四点要求）：
1. 第二部分填写方法写明回档闭环：填完→保存→告诉 AI「已填写完成」→AI 开始修改；
2. 填写体验：原子拆分「要填几个信息就给几个格」，每格＝标签（要填的信息名称）＋ SDT 内容控件填写格；
   格内灰色占位提示（含格式要求）在输入时自动消失；必填格标签前红色★，首部标注总数防漏填；
3. 标准化审核：配套 validate_fill.py 回档前校验（身份证18位/信用代码18位/手机号11位/报价≤控制价/日期/社保月份等）；
4. 信息仅作填入使用：回填完成后填入版与审核副本即销毁删除。
"""
import os
from xml.sax.saxutils import escape as _xml_escape
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement, parse_xml

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_XML_ESC = {"\"": "&quot;", "'": "&apos;"}


def esc(s):
    return _xml_escape(str(s), _XML_ESC)


# ============================================================ PROJECT 配置区（每项目修改）
PROJECT = {
    "project_name": "扬州地区2020-2021年度新建居住区供配电项目变压器采购五标段",
    "tenderer": "国网江苏省电力有限公司扬州供电分公司",
    "version": "v5.1_20261122",
    "goods": "10kV干式变压器 SCB11-1000/10（下进线、304不锈钢外壳）×2台",
    "ceiling": "21.24万元",
    "ceiling_num": 212400.0,
    "out": r"D:\HUAWEI ICT\biddocument_generator_agent\data_workspace\project_work_data\回复A\国网江苏扬州变压器采购五标段\缺失项与填写指引_扬州变压器采购五标段_v5.1_20261122.docx",
}

# 第一部分：缺失信息清单（去重：同一信息多处使用只列一条）
# ITEMS 结构：(编号, 项目名, 说明, [(字段标签, tag, 占位提示(含格式要求), 校验规则, 类型, 是否必填), ...])
# 校验规则：non_empty / any / scan / credit_code / id_card / mobile / phone / email /
#           price_any / price_le / num_lte:N / date / months_2020
# 类型：text(文字) / scan(扫描件·粘贴图片)
ITEMS = [
    (1, "投标人名称", "该信息出现于标书约30处（封面、投标函、报价表、偏离表、授权委托书、承诺书、各册签署行等），只需填写一次，回档时自动同步至全部位置；全称须与营业执照完全一致。", [
        ("投标人名称", "F01_01", "请填写全称，须与营业执照完全一致", "non_empty", "text", True),
    ]),
    (2, "统一社会信用代码", "18位代码，与营业执照一致；出现于申请人基本情况表、12.4承诺书、13.3信用声明等位置。", [
        ("统一社会信用代码", "F02_01", "18位数字或大写字母，末位可为X", "credit_code", "text", True),
    ]),
    (3, "法定代表人姓名及身份证号", "出现于四、授权委托书（签发人）、五、法定代表人身份证明、12.1授权委托书（资格审查用）。", [
        ("法定代表人姓名", "F03_01", "请填写姓名，与身份证一致", "non_empty", "text", True),
        ("法定代表人身份证号", "F03_02", "18位数字，末位可为X", "id_card", "text", True),
    ]),
    (4, "委托代理人姓名及身份证号", "须为投标人本单位在职人员；出现于四、授权委托书、12.1、12.7（与社保缴纳证明姓名一致）。", [
        ("委托代理人姓名", "F04_01", "请填写姓名，须为本单位在职人员", "non_empty", "text", True),
        ("委托代理人身份证号", "F04_02", "18位数字，末位可为X", "id_card", "text", True),
    ]),
    (5, "企业住所（注册地址）、注册资本、成立时间", "以营业执照为准；出现于六、申请人基本情况表及12.2简介。", [
        ("企业住所（注册地址）", "F05_01", "请填写注册地址，与营业执照一致", "non_empty", "text", True),
        ("注册资本", "F05_02", "如：21000万元", "non_empty", "text", True),
        ("成立时间", "F05_03", "格式如：2008年8月21日", "date", "text", True),
    ]),
    (6, "联系人、电话、传真、邮箱", "出现于封面、一、投标函及签章联系栏。", [
        ("联系人", "F06_01", "请填写联系人姓名", "non_empty", "text", True),
        ("联系电话（手机）", "F06_02", "11位数字，以1开头", "mobile", "text", True),
        ("传真", "F06_03", "无传真可填“无”", "any", "text", False),
        ("电子邮箱", "F06_04", "格式如：abc@company.com", "email", "text", True),
    ]),
    (7, "投标总报价（大写＋小写）及分项报价", "投标函填总价（大写），报价汇总表填2.1货物分项/2.2备品备件/2.3专用仪器仪表及工具；合计不超过21.24万元；大小写一致，分项合计须等于总价小写。", [
        ("投标总报价（大写）", "F07_01", "如：贰拾万零捌仟元整", "non_empty", "text", True),
        ("投标总报价（小写·元）", "F07_02", "仅填数字，不超过212400", "price_le", "text", True),
        ("2.1 货物分项报价（元）", "F07_03", "仅填数字，≤212400", "price_any", "text", True),
        ("2.2 备品备件报价（元）", "F07_04", "仅填数字，无则填0", "price_any", "text", True),
        ("2.3 专用仪器仪表及工具报价（元）", "F07_05", "仅填数字，无则填0", "price_any", "text", True),
    ]),
    (8, "技术参数实测值（5项优于＋轨距）", "须与型式试验报告实测一致，未达则按实测值改；出现于技术二参数响应表（第17/22/23/25/26/27行）及3.4表。", [
        ("局部放电量（pC）", "F08_01", "仅填数字，≤5", "num_lte:5", "text", True),
        ("绕组温升（K）", "F08_02", "仅填数字，≤95", "num_lte:95", "text", True),
        ("空载损耗（限值的%）", "F08_03", "仅填数字，≤97", "num_lte:97", "text", True),
        ("负载损耗（限值的%）", "F08_04", "仅填数字，≤97", "num_lte:97", "text", True),
        ("噪声（dB）", "F08_05", "仅填数字，≤68", "num_lte:68", "text", True),
        ("轨距（mm×mm）", "F08_06", "如：820×660", "non_empty", "text", True),
    ]),
    (9, "供货业绩明细（合同＋发票）", "2017年1月1日以来干式变压器供货业绩，单项合同价≥20万元，缺发票不认定；出现于商务十一业绩一览表及附件、12.3近三年一览表。", [
        ("业绩合同清单（文字）", "F09_01", "逐条写：项目名称、买方、时间、金额（≥20万元）", "non_empty", "text", True),
        ("合同及对应发票扫描件", "F09_02", "请将扫描件图片复制后粘贴到本格（可粘贴多页）", "scan", "scan", True),
    ]),
    (10, "项目负责人（姓名/职称/电话）", "出现于技术6.1人员表；中标后未经买方同意不得更换。", [
        ("项目负责人姓名", "F10_01", "请填写姓名", "non_empty", "text", True),
        ("职称", "F10_02", "如：高级工程师", "non_empty", "text", True),
        ("联系电话", "F10_03", "11位数字，以1开头", "mobile", "text", True),
    ]),
    (11, "售后服务机构、地址、人员、热线", "出现于技术7.1网点表（影响售后服务机构评分1分）。", [
        ("售后服务机构名称", "F11_01", "请填写机构名称", "non_empty", "text", True),
        ("售后地址", "F11_02", "请填写详细地址", "non_empty", "text", True),
        ("售后人员", "F11_03", "请填写人员姓名", "non_empty", "text", True),
        ("服务热线", "F11_04", "手机或座机（可含区号与“-”）", "phone", "text", True),
    ]),
    (12, "质保期满后清包/大包年度维保报价", "出现于技术7.4报价表；可参考设备价3%~5%/年。", [
        ("质保期满后清包年度维保报价（元/年）", "F12_01", "仅填数字，可参考设备价3%~5%", "price_any", "text", True),
        ("质保期满后大包年度维保报价（元/年）", "F12_02", "仅填数字，可参考设备价3%~5%", "price_any", "text", True),
    ]),
    (13, "授权委托人养老保险缴纳证明", "社保部门出具，覆盖2020年9月—11月，体现投标人单位名称；出现于商务12.7。", [
        ("养老保险缴纳证明（扫描件）", "F13_01", "请将扫描件图片复制后粘贴到本格（可粘贴多页）", "scan", "scan", True),
        ("社保缴纳覆盖月份", "F13_02", "须覆盖2020年9月—11月，如：2020年9月至2020年11月", "months_2020", "text", True),
    ]),
    (14, "营业执照（副本）扫描件", "加盖公章，经营范围覆盖变压器制造或销售；出现于商务12.5。", [
        ("营业执照（副本）扫描件", "F14_01", "请将扫描件图片复制后粘贴到本格", "scan", "scan", True),
    ]),
    (15, "ISO 9001质量管理体系认证证书", "有效期内，认证范围覆盖10kV干式变压器；出现于商务八。", [
        ("ISO 9001认证证书扫描件", "F15_01", "请将扫描件图片复制后粘贴到本格", "scan", "scan", True),
    ]),
    (16, "技术认证相关证明材料（如有）", "无相关材料填“不涉及”；出现于商务八。", [
        ("技术认证相关证明材料", "F16_01", "有则粘贴图片，无则填“不涉及”", "any", "scan", False),
    ]),
    (17, "制造许可证／生产资质", "覆盖10kV干式变压器；出现于商务十。", [
        ("制造许可证扫描件", "F17_01", "请将扫描件图片复制后粘贴到本格", "scan", "scan", True),
    ]),
    (18, "产品有效型式试验报告", "覆盖SCB11-1000/10或同族更大容量，含封面、试验项目页、数据页、结论页、机构资质页；出现于商务九、技术8.2。", [
        ("型式试验报告扫描件", "F18_01", "请将扫描件图片复制后粘贴到本格（可粘贴多页）", "scan", "scan", True),
    ]),
    (19, "产品样本", "SCB11-1000/10外形图、外形尺寸及重量表、轨距、技术参数；出现于技术8.1。", [
        ("产品样本扫描件", "F19_01", "请将扫描件图片复制后粘贴到本格（可粘贴多页）", "scan", "scan", True),
    ]),
    (20, "信用查询报告", "信用中国＋国家企业信用信息公示系统，查询日期在投标截止前20日内，加盖公章；出现于商务13.3。", [
        ("信用查询报告扫描件", "F20_01", "请将扫描件图片复制后粘贴到本格", "scan", "scan", True),
    ]),
    (21, "投标保证金缴纳凭证/银行保函", "3000元，从基本账户转出；保函须由基本账户开户行出具；出现于商务13.1。", [
        ("投标保证金凭证/保函扫描件", "F21_01", "请将扫描件图片复制后粘贴到本格", "scan", "scan", True),
    ]),
    (22, "原厂商针对本项目授权书", "仅代理商适用（同一品牌只能授权一家）；投标人为制造商时填“不涉及”；出现于商务12.6。", [
        ("原厂商授权书扫描件", "F22_01", "代理商请粘贴图片；制造商填“不涉及”", "any", "scan", False),
    ]),
    (23, "主要部件产地/品牌", "出现于技术3.6部件材料表。", [
        ("硅钢片产地/品牌", "F23_01", "请填写供应商及品牌", "non_empty", "text", True),
        ("铜材产地/品牌", "F23_02", "请填写供应商及品牌", "non_empty", "text", True),
        ("环氧树脂产地/品牌", "F23_03", "请填写供应商及品牌", "non_empty", "text", True),
        ("温控器产地/品牌", "F23_04", "请填写供应商及品牌", "non_empty", "text", True),
        ("风机产地/品牌", "F23_05", "请填写供应商及品牌", "non_empty", "text", True),
    ]),
]

# 第三部分：位置一览（按标书阅读顺序：商务册封面→末章，技术册封面→末章）
BIZ_LOCS = [
    ("封面", "1、6"),
    ("一、投标函", "1、6、7（总价大写）"),
    ("二、投标报价汇总表（2.1货物分项/2.2备品备件/2.3专用仪器仪表及工具）", "7"),
    ("三、商务条款偏离表（表末签署行）", "1、4"),
    ("四、授权委托书", "1、3、4"),
    ("五、法定代表人身份证明", "1、3"),
    ("六、申请人基本情况表及附件", "1、2、5、6"),
    ("七、付款方式及质量保证期承诺书（签署行）", "1、4"),
    ("八、质量管理体系认证证书及技术认证相关证明材料", "15、16"),
    ("九、产品有效的型式试验报告", "18"),
    ("十、制造许可证", "17"),
    ("十一、企业业绩（一览表＋合同发票附件）", "9"),
    ("十二、资格审查申请书：12.1授权委托书（资格审查用）", "1、3、4"),
    ("十二、资格审查申请书：12.2申请资格审查人简介", "1、5"),
    ("十二、资格审查申请书：12.3企业近三年已完及在建工程一览表", "9"),
    ("十二、资格审查申请书：12.4承诺书（材料真实性）", "1、2"),
    ("十二、资格审查申请书：12.5企业营业执照", "14"),
    ("十二、资格审查申请书：12.6原厂商针对本项目授权证书（如有）", "22"),
    ("十二、资格审查申请书：12.7授权委托人养老保险缴纳证明材料", "13"),
    ("十三、其他商务材料：13.1投标保证金缴纳凭证", "21"),
    ("十三、其他商务材料：13.2廉洁承诺书（签署行）", "1"),
    ("十三、其他商务材料：13.3信用查询与声明", "1、2、20"),
    ("十三、其他商务材料：13.4用章说明（签署行）", "1"),
]
TECH_LOCS = [
    ("封面", "1"),
    ("一、技术条款偏离表（表末签署行）", "1、4"),
    ("二、技术参数响应表（第17/22/23/25/26/27行）", "8"),
    ("三、技术规格书：3.4主要技术参数表", "8"),
    ("三、技术规格书：3.6主要部件及材料表（产地/品牌栏）", "23"),
    ("六、投标货物的调试等方案：6.1组织机构与人员配备（项目负责人）", "10"),
    ("七、售后服务：7.1服务体系与网点表", "11"),
    ("七、售后服务：7.4质保期满后服务（清包/大包报价表）", "12"),
    ("八、产品样本及技术资料：8.1产品样本", "19"),
    ("八、产品样本及技术资料：8.2有效型式试验报告", "18"),
]
WARNINGS = [
    "报价红线：不得超过招标控制价21.24万元，不得低于成本价；报价大小写必须一致，分项合计须等于总价小写。",
    "废标雷区：社保月份须覆盖2020年9—11月且与授权委托书姓名一致；信用报告查询日期须在投标截止前20日内；营业执照须存续状态。",
    "偏离规则：仅允许正偏离，不允许负偏离；实质性条款只能“无偏离/正偏离”。",
    "签章：一律使用公司公章（鲜章），不得用业务章/专用章替代；逐页签字处签全名（非打印体）。",
    "两册独立：商务文件、技术文件分别装订、分别密封，目录各自从“一”起算，不得接续编号。",
    "目录页码：两册目录与页码为Word自动域，打开后全选（Ctrl+A）按F9更新。",
    "正文干净：标书正文不得出现任何内部批注；所有编制指引均在本指引内。",
]
# ============================================================ 配置区结束

HEAD_FONT = "黑体"
BODY_FONT = "仿宋"
FONT_LATIN = "Times New Roman"
_SDT_SEQ = [100000]


def set_font(run, name=BODY_FONT, size=12, bold=False, color=None):
    run.font.name = FONT_LATIN
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def para(doc, text, size=12, bold=False, align=None, font=BODY_FONT,
         indent_first=True, space_after=6, color=None, line=1.5):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    if indent_first:
        pf.first_line_indent = Pt(size * 2)
    if align is not None:
        p.alignment = align
    r = p.add_run(text)
    set_font(r, font, size, bold, color)
    return p


def h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(8)
    r = p.add_run(text)
    set_font(r, HEAD_FONT, 16, True, (0x1F, 0x4E, 0x79))
    return p


def h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    set_font(r, HEAD_FONT, 13, True, (0x2B, 0x6C, 0xB0))
    return p


def set_cell_bg(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)


def set_cell_valign(cell, val="center"):
    tcPr = cell._tc.get_or_add_tcPr()
    v = OxmlElement("w:vAlign")
    v.set(qn("w:val"), val)
    tcPr.append(v)


def set_cell_text(cell, text, size=10.5, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT, font=BODY_FONT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    set_font(r, font, size, bold)


def make_table(doc, rows, widths, header=True, font_size=10):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = 1
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.width = Cm(widths[j])
            if header and i == 0:
                set_cell_bg(c, "D9E2F3")
                set_cell_text(c, val, font_size, True, WD_ALIGN_PARAGRAPH.CENTER, HEAD_FONT)
            else:
                set_cell_text(c, val, font_size)
    return t


def make_sdt(tag, label, hint):
    """生成 Word 内容控件（SDT）：格内灰字占位提示，输入时自动消失。"""
    _SDT_SEQ[0] += 1
    sid = _SDT_SEQ[0]
    xml = (
        '<w:sdt xmlns:w="{w}">'
        '<w:sdtPr>'
        '<w:alias w:val="{label}"/>'
        '<w:tag w:val="{tag}"/>'
        '<w:id w:val="{sid}"/>'
        '<w:placeholder><w:docPart w:val="DefaultPlaceholder_{sid}"/></w:placeholder>'
        '<w:showingPlcHdr/>'
        '</w:sdtPr>'
        '<w:sdtContent>'
        '<w:p><w:pPr><w:spacing w:after="40" w:line="280" w:lineRule="auto"/>'
        '<w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="仿宋"/>'
        '<w:color w:val="808080"/><w:sz w:val="18"/></w:rPr></w:pPr>'
        '<w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="仿宋"/>'
        '<w:color w:val="808080"/><w:sz w:val="18"/></w:rPr>'
        '<w:t xml:space="preserve">{hint}</w:t></w:r>'
        '</w:p>'
        '</w:sdtContent>'
        '</w:sdt>'
    ).format(w=W_NS, label=esc(label), tag=esc(tag), sid=sid, hint=esc(hint))
    return parse_xml(xml)


def fill_cell_sdt(cell, tag, label, hint):
    """在单元格内放入 SDT 填写格（去掉空段落，直接挂 w:sdt）。"""
    cell.text = ""
    cell._tc.remove(cell.paragraphs[0]._p)
    cell._tc.append(make_sdt(tag, label, hint))


def set_row_height(row, twips):
    trPr = row._tr.get_or_add_trPr()
    trH = OxmlElement("w:trHeight")
    trH.set(qn("w:val"), str(twips))
    trH.set(qn("w:hRule"), "atLeast")
    trPr.append(trH)


def label_text(cell, label, required):
    """标签格：必填红色★＋标签名；选填灰色○＋（选填）。"""
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.2
    if required:
        r = p.add_run("★ ")
        set_font(r, BODY_FONT, 10, True, (0xC0, 0x00, 0x00))
    else:
        r = p.add_run("○ ")
        set_font(r, BODY_FONT, 10, False, (0x99, 0x99, 0x99))
    r2 = p.add_run(label)
    set_font(r2, BODY_FONT, 10, required, None)
    if not required:
        r3 = p.add_run("（选填）")
        set_font(r3, BODY_FONT, 8, False, (0x99, 0x99, 0x99))


def field_table(doc, fields):
    """每字段一行：标签格（前）＋ SDT 填写格（后）；扫描件格行高加大。"""
    t = doc.add_table(rows=len(fields), cols=2)
    t.style = "Table Grid"
    t.autofit = False
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    t._tbl.tblPr.append(layout)
    for i, (label, tag, hint, rule, kind, required) in enumerate(fields):
        row = t.rows[i]
        lc, bc = row.cells[0], row.cells[1]
        lc.width = Cm(4.0)
        bc.width = Cm(12.0)
        set_cell_bg(lc, "F2F2F2")
        set_cell_valign(lc)
        set_cell_valign(bc)
        label_text(lc, label, required)
        fill_cell_sdt(bc, tag, label, hint)
        if kind == "scan":
            set_row_height(row, 2160)  # 扫描件格加高，便于粘贴图片
    return t


def build():
    doc = Document()
    for s in doc.sections:
        s.top_margin = Cm(2.5)
        s.bottom_margin = Cm(2.5)
        s.left_margin = Cm(2.8)
        s.right_margin = Cm(2.2)

    all_fields = [f for item in ITEMS for f in item[3]]
    n_total = len(all_fields)
    n_req = sum(1 for f in all_fields if f[5])
    n_opt = n_total - n_req

    # 标题
    para(doc, "缺 失 项 与 填 写 指 引", 22, True, WD_ALIGN_PARAGRAPH.CENTER, HEAD_FONT, False, 12, (0x1F, 0x4E, 0x79))
    para(doc, "（填入回档模式）", 13, False, WD_ALIGN_PARAGRAPH.CENTER, HEAD_FONT, False, 10, (0x2B, 0x6C, 0xB0))
    para(doc, "", 6, False, WD_ALIGN_PARAGRAPH.CENTER, BODY_FONT, False, 2)
    para(doc, "项目名称：%s" % PROJECT["project_name"], 12, False, WD_ALIGN_PARAGRAPH.CENTER, BODY_FONT, False, 4)
    para(doc, "招标人：%s        采购内容：%s" % (PROJECT["tenderer"], PROJECT["goods"]), 11, False, WD_ALIGN_PARAGRAPH.CENTER, BODY_FONT, False, 4)
    para(doc, "控制价：%s        版本：%s" % (PROJECT["ceiling"], PROJECT["version"]), 11, False, WD_ALIGN_PARAGRAPH.CENTER, BODY_FONT, False, 4)
    para(doc, "（本指引仅供投标人内部使用，不属于投标文件，不得编入标书递交）", 10, False, WD_ALIGN_PARAGRAPH.CENTER, BODY_FONT, False, 4, (0x99, 0x99, 0x99))

    # ============ 第一部分
    h1(doc, "第一部分　缺失信息与填写区")
    para(doc, "填写规则：本部分共 %d 个填写格——必填 %d 格（标签前带红色★，请重点核对，切勿漏填）、选填 %d 格。"
              "每个信息只填一次；同一信息在标书多处使用时自动同步，无需重复填写。文字格直接键入（格内灰色提示在输入时自动消失）；"
              "扫描件格直接复制粘贴图片。全部填完后保存，并告诉 AI“已填写完成”，AI 将自动审核并回填。"
              % (n_total, n_req, n_opt), 11, False, None, BODY_FONT, False, 8, (0x66, 0x66, 0x66))

    for (nid, name, desc, fields) in ITEMS:
        n_req_i = sum(1 for f in fields if f[5])
        h2(doc, "【%d】%s（共%d格：必填%d格、选填%d格）" % (nid, name, len(fields), n_req_i, len(fields) - n_req_i))
        para(doc, "缺什么／怎么填：%s" % desc, 11, False, None, BODY_FONT, False, 4)
        field_table(doc, fields)
        para(doc, "", 4, False, None, BODY_FONT, False, 2)

    para(doc, "※ 第一部分填写完毕：请保存本文件，然后告诉 AI“已填写完成”，AI 将启动标准化审核并开始修改标书。",
         10.5, True, None, BODY_FONT, False, 8, (0xC0, 0x00, 0x00))

    # ============ 第二部分
    doc.add_page_break()
    h1(doc, "第二部分　功能介绍与填写方法")
    h2(doc, "一、本指引的功能")
    for t in [
        "1．本指引与《商务文件》《技术文件》配套使用，专用于收集标书正文中的空缺信息。",
        "2．第一部分按“要填几个信息就给几个格”拆分：每格前面标明要填的信息名称（标签），带红色★的为必填格，本指引首部已注明必填格总数，防止漏填；同一信息多处使用只列一格，填一次即可。",
        "3．每个填写格为 Word 内容控件：格内灰色提示文字（含格式要求）在开始输入时自动消失；扫描件格可直接复制粘贴图片，格高自动扩展。",
        "4．第三部分按标书从第一页到最后一页的顺序，列出每条缺失信息在标书中的全部出现位置，供回填时定位。",
    ]:
        para(doc, t, 11.5, False, None, BODY_FONT, False, 4)
    h2(doc, "二、填写方法（回档流程）")
    for t in [
        "1．逐格填写第一部分：文字格直接键入，格子里的灰色提示在输入时自动消失；扫描件格将图片复制后直接粘贴进去（可粘贴多页）。",
        "2．带红色★的必填格一个都不能漏；与投标人无关的项（如非代理商时的原厂商授权书）在该格填写“不涉及”。",
        "3．全部填写完成后，点击保存；然后告诉 AI“已填写完成”——AI 收到后即开始修改标书。",
        "4．AI 回档前先做标准化审核：身份证号（18位）、统一社会信用代码（18位）、手机号（11位）、报价金额（数字且不超过21.24万元）、日期格式、社保覆盖月份、分项合计与总价一致性等自动校验；发现错误会标红并出具审核报告，请按报告修改后再次保存并告知 AI。",
        "5．审核通过后，AI 按第三部分位置表把信息写回标书对应位置，生成新版本标书（另存新版本号，不覆盖旧版）。",
        "6．保密与销毁：所有信息仅用于本次标书回填；回填完成后，本填入版文件（含审核副本）立即销毁删除，不留存、不入档、不进记忆。请勿在本指引之外另行提供无关信息。",
        "7．所有信息须真实有效，不得编造；证书编号、金额、日期等以原件为准。",
    ]:
        para(doc, t, 11.5, False, None, BODY_FONT, False, 4)
    h2(doc, "三、本项目关键合规提醒")
    for t in WARNINGS:
        para(doc, "· " + t, 11.5, False, None, BODY_FONT, False, 4)

    # ============ 第三部分
    doc.add_page_break()
    h1(doc, "第三部分　缺失信息位置一览（按标书阅读顺序）")
    para(doc, "说明：下表按标书第一页到最后一页的顺序排列——商务册从封面到末章，技术册从封面到末章；"
              "“对应缺失信息”栏的编号与第一部分填写区一一对应；页码以 Word 更新目录后为准。", 11, False, None, BODY_FONT, False, 8, (0x66, 0x66, 0x66))

    h2(doc, "商务册（扬州变压器采购五标段_投标文件_商务文件.docx）")
    rows = [["顺序", "标书位置", "对应缺失信息（编号）"]] + [[str(i + 1), loc, ids] for i, (loc, ids) in enumerate(BIZ_LOCS)]
    make_table(doc, rows, [1.4, 10.8, 4.0])

    h2(doc, "技术册（扬州变压器采购五标段_投标文件_技术文件.docx）")
    rows = [["顺序", "标书位置", "对应缺失信息（编号）"]] + [[str(i + 1), loc, ids] for i, (loc, ids) in enumerate(TECH_LOCS)]
    make_table(doc, rows, [1.4, 10.8, 4.0])

    os.makedirs(os.path.dirname(PROJECT["out"]), exist_ok=True)
    doc.save(PROJECT["out"])
    print("SAVED:", PROJECT["out"])
    print("TOTAL_FIELDS:", n_total, "REQUIRED:", n_req, "OPTIONAL:", n_opt)


if __name__ == "__main__":
    build()
