# -*- coding: utf-8 -*-
"""
通用投标文件生成器（双册：商务文件 / 技术文件）

用法：
  1) 修改 PROJECT 配置区（项目名称、编号、包号、投标人、日期、招标人等）
  2) 运行脚本，输出 <商务文件>.docx 与 <技术文件>.docx
  3) 全篇下划线处为待填数据，统一用「＿」占位，正文不含任何批注

章节取舍：每个章节函数对应一个招标文件要求项；本项目不涉及的章节保留标题并写
「本项目不涉及」，不做删除，便于不同招标文件复用。
"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# ============================ 配置区 ============================
PROJECT = {
    "batch_name": "扬州地区 2020-2021 年度新建居住区供配电项目变压器采购五标段",
    "doc_type": "货物招标",
    "bid_no": "YZS202007003023",
    "lot_no": "/",
    "lot_name": "变压器采购五标段",
    "buyer": "国网江苏省电力有限公司扬州供电分公司",
    "agent": "扬州苑工程招标咨询有限公司",
    "bidder": "北京兴业建达电气有限公司",
    "credit_code": "91110111679635087L",
    "legal_person": "谷会军",
    "legal_title": "总经理",
    "reg_capital": "21000",
    "found_date": "2008年8月21日",
    "address": "北京市房山区德润南路9号院3号楼3层398",
    "factory": "北京市房山区城关街道顾八路1区7号",
    "postcode": "102400",
    "tel": "010-57403050",
    "warranty_years": "9",
    "delivery_period": "合同签订后30日历天",
    "goods_name": "10kV干式变压器",
    "goods_model": "SCB11-1000/10，Dyn11，下进线，带温控装置、冷却风机、"
                   "配变超温远程告警装置及2mm厚304不锈钢外壳（防护等级≥IP20）",
    "goods_qty": "2",
    "date": "＿＿＿＿年＿＿月＿＿日",
    # 输出目录：优先读环境变量 BID_OUT_DIR，便于换项目时不改脚本
    "out_dir": os.environ.get(
        "BID_OUT_DIR",
        r"D:\HUAWEI ICT\biddocument_generator_agent\data_workspace\project_work_data\回复A\国网江苏扬州变压器采购五标段",
    ),
    "biz_file": "商务文件_扬州变压器采购五标段_v2_20261119.docx",
    "tech_file": "技术文件_扬州变压器采购五标段_v2_20261119.docx",
}

BLANK = "＿" * 10
BLANK_S = "＿" * 6

# ============================ 排版基元 ============================

def new_doc(volume):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = Cm(2.4)
    sec.bottom_margin = Cm(2.2)

    normal = doc.styles['Normal']
    normal.font.name = 'Times New Roman'
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

    # 页脚：第 X 页 共 Y 页
    footer_p = sec.footer.paragraphs[0]
    footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(footer_p, "第 ", 9)
    _field(footer_p, "PAGE")
    _run(footer_p, " 页 共 ", 9)
    _field(footer_p, "NUMPAGES")
    _run(footer_p, " 页", 9)
    return doc


def _run(para, text, size=12, bold=False, font='宋体'):
    r = para.add_run(text)
    r.font.name = 'Times New Roman'
    r.font.size = Pt(size)
    r.font.bold = bold
    r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), font)
    return r


def _field(para, code):
    r = para.add_run()
    r.font.size = Pt(9)
    begin = OxmlElement('w:fldChar'); begin.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve'); instr.text = code
    end = OxmlElement('w:fldChar'); end.set(qn('w:fldCharType'), 'end')
    r._r.append(begin); r._r.append(instr); r._r.append(end)


def para(doc, text='', size=12, bold=False, align='left', indent=True, after=6, before=0):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    if align == 'center':
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == 'right':
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if indent:
            p.paragraph_format.first_line_indent = Pt(24)
    if text:
        _run(p, text, size=size, bold=bold)
    return p


def title(doc, text, size=16):
    return para(doc, text, size=size, bold=True, align='center', indent=False, after=10, before=6)


def sec_head(doc, text):
    """一级章节标题：1．投标函"""
    return para(doc, text, size=14, bold=True, indent=False, after=8, before=12)


def sub_head(doc, text):
    """二级标题：2.1 货物分项报价表"""
    return para(doc, text, size=12, bold=True, indent=False, after=6, before=6)


def gap(doc, label, align='left', indent=True):
    return para(doc, label + BLANK, align=align, indent=indent)


def table(doc, headers, rows, widths=None, font_size=9, header_bg='D9E2F3'):
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    for j, h in enumerate(headers):
        cell = t.cell(0, j)
        cell.text = ''
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _run(p, h, size=font_size, bold=True)
        _shade(cell, header_bg)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.cell(i + 1, j)
            cell.text = ''
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if (widths and j == len(row) - 1) else WD_ALIGN_PARAGRAPH.CENTER
            _run(p, str(val), size=font_size)
    if widths:
        for j, w in enumerate(widths):
            for row in t.rows:
                row.cells[j].width = Cm(w)
    para(doc, '', after=4)
    return t


def _shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hex_color)
    tcPr.append(shd)


def cover(doc, volume):
    for _ in range(3):
        para(doc, '', indent=False)
    para(doc, PROJECT['batch_name'], size=18, bold=True, align='center', indent=False, after=18)
    para(doc, '投标文件', size=34, bold=True, align='center', indent=False, after=18)
    para(doc, volume, size=22, bold=True, align='center', indent=False, after=40)
    para(doc, f"招标编号：{PROJECT['bid_no']}", size=13, align='center', indent=False, after=8)
    para(doc, f"标段名称：{PROJECT['lot_name']}", size=13, align='center', indent=False, after=8)
    para(doc, f"包    号：{PROJECT['lot_no']}", size=13, align='center', indent=False, after=28)
    para(doc, f"投 标 人：{PROJECT['bidder']}", size=13, align='center', indent=False, after=10)
    para(doc, "法定代表人或其授权代表人：", size=13, align='center', indent=False, after=30)
    para(doc, PROJECT['date'], size=13, align='center', indent=False)
    doc.add_page_break()


def sign_block(doc, with_legal=True):
    p = para(doc, '', after=12)
    para(doc, f"投标人：{PROJECT['bidder']}（盖单位章）", align='right', indent=False)
    if with_legal:
        para(doc, f"法定代表人或其授权委托人（签字或盖章）：{BLANK_S}", align='right', indent=False)
    para(doc, f"日期：{PROJECT['date']}", align='right', indent=False)


# ============================ 商务文件 ============================

def build_business():
    doc = new_doc('商务部分')
    cover(doc, '商务部分')

    # ---------- 评标响应表 ----------
    title(doc, '评标响应表')
    table(doc,
          ['序号', '评审要素', '分值', '评审细则', '投标人响应'],
          [
              ['1', '投标报价', '45', '按招标文件第二章评标办法计算报价得分，报价不得超出招标控制价', '详见"2、投标报价汇总表"'],
              ['2', '技术响应', '25', '技术参数全部满足招标要求得基本分15分；短路阻抗、空载损耗、负载损耗、噪声水平、温升限值、局部放电水平每优于一项加2分', '详见技术文件"1、技术参数响应表"'],
              ['3', '商务响应', '5', '完全响应招标文件商务条款（供货期、付款方式、履约保证、质保期等）得满分', '详见"4、付款方式及质量保证期承诺书"、"5、商务条款偏离表"'],
              ['4', '售后服务', '10', '售后机构地点及人员配置1分；售后服务内容2分；响应时间及方式1分；质保内容5分（质保3年得2分，每增加1年加0.5分，最高5分）；培训计划1分', '详见"18、售后服务"'],
              ['5', '安装及调试方案', '10', '干式变压器标准安装指导说明书4分；产品调试说明书4分；紧急故障免费备品备件安装调试2分', '详见技术文件"9、投标货物的调试等方案"'],
              ['6', '业绩', '5', '2017年1月1日以来单项合同金额20万元及以上的干式变压器供货业绩，每个1分，最高5分', '详见技术文件"11、业绩信息应答文件"'],
          ],
          widths=[1.2, 2.6, 1.2, 7.2, 4.0], font_size=9)

    # ---------- 第一部分 资格审查申请书 ----------
    doc.add_page_break()
    title(doc, '第一部分  资格审查申请书', size=18)
    for _ in range(2):
        para(doc, '', indent=False)
    gap(doc, '项目名称：', indent=False)
    para(doc, f"投标申请人：{PROJECT['bidder']}（盖  章）", indent=False, after=12)
    para(doc, f"法定代表人或其委托代理人：{BLANK}（签字或盖章）", indent=False, after=12)
    para(doc, f"地    址：{PROJECT['address']}", indent=False, after=12)
    gap(doc, '日    期：', indent=False)

    doc.add_page_break()
    title(doc, '目    录')
    for item in ['1、法定代表人授权委托书原件',
                 '2、申请资格审查人简介',
                 '3、企业近三年已完工程及目前在建工程一览表',
                 '4、承诺书原件（招标人、招标代理机构与投标人三方约定）',
                 '5、企业营业执照',
                 '6、原厂商针对本项目授权证书（如有）',
                 '7、由社保部门出具的投标人为授权委托人缴纳养老保险费用的证明材料']:
        para(doc, item, indent=False)

    doc.add_page_break()
    sub_head(doc, '1、法定代表人授权委托书')
    gap(doc, '本授权委托书声明：我 谷会军（姓名）系 北京兴业建达电气有限公司（投标人名称）的法定代表人，现授权委托我单位的 ', indent=False)
    para(doc, f"{BLANK}（姓名）为我公司代理人。代理人在 {PROJECT['batch_name']} 项目招标投标活动中所签署的一切文件和处理与之有关的一切事务，我均予以承认。")
    para(doc, '代理人无转委权。特此委托。')
    sign_block(doc, with_legal=False)
    para(doc, f"法定代表人：{PROJECT['legal_person']}（签字并盖章）", align='right', indent=False)
    para(doc, '（附：代理人身份证复印件正、反面）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    doc.add_page_break()
    sub_head(doc, '2、申请资格审查人简介')
    table(doc, ['单位名称', '地址'],
          [[PROJECT['bidder'], PROJECT['address']]], widths=[6.0, 10.0])
    table(doc, ['资质等级', '单位性质'],
          [[BLANK_S, '其他有限责任公司']], widths=[6.0, 10.0])
    table(doc, ['法定代表人', '联系人'],
          [[PROJECT['legal_person'], BLANK_S]], widths=[6.0, 10.0])
    table(doc, ['联系电话', '电子邮箱'],
          [[BLANK_S, BLANK_S]], widths=[6.0, 10.0])
    para(doc, '申请资格审查人组织机构和人员概况：', indent=False)
    table(doc, ['部门/岗位', '人数', '主要职责'],
          [[BLANK_S, BLANK_S, BLANK_S] for _ in range(5)], widths=[5.0, 3.0, 8.0])

    doc.add_page_break()
    sub_head(doc, '3、企业近三年已完工程及目前在建工程一览表')
    table(doc, ['项目名称', '建设单位', '合同价格\n(万元)', '开、竣工时间', '质量评定结果', '奖惩情况'],
          [[BLANK_S] * 6 for _ in range(6)],
          widths=[5.0, 4.0, 2.4, 3.0, 2.4, 1.6])

    doc.add_page_break()
    sub_head(doc, '4、承诺书原件（招标人、招标代理机构与投标人三方约定）')
    para(doc, f"致：{PROJECT['buyer']}（招标人）、{PROJECT['agent']}（招标代理机构）", indent=False)
    para(doc, f"我公司自愿参加贵单位 {PROJECT['batch_name']} 项目的投标，并接受对我公司的资格审查，我公司承诺：根据贵单位提出的资格审查合格条件标准和要求，本公司没有因骗取中标或者严重违约以及发生重大工程质量、安全生产事故等问题，被有关部门暂停投标资格并在暂停期内；本公司递交的资格审查申请书中的内容没有隐瞒、虚假、伪造等弄虚作假行为。如发现该行为，贵单位可以拒绝我公司投标，如已中标，可取消我公司中标资格，并接受建设行政主管部门对我公司弄虚作假、违反公平和诚实信用原则做出的任何处理。")
    sign_block(doc, with_legal=False)
    para(doc, f"法定代表人：{PROJECT['legal_person']}（签字）", align='right', indent=False)

    doc.add_page_break()
    sub_head(doc, '5、企业营业执照')
    para(doc, '（企业营业执照扫描件，加盖单位公章）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    sub_head(doc, '6、原厂商针对本项目授权证书（如有）')
    para(doc, '本项目投标人为投标产品生产商，本条不涉及。', indent=False)

    sub_head(doc, '7、由社保部门出具的投标人为授权委托人缴纳养老保险费用的证明材料')
    para(doc, '（社保部门出具的授权委托人养老保险缴纳证明扫描件）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    # ---------- 第二部分 商务部分 ----------
    doc.add_page_break()
    title(doc, '第二部分  商务部分', size=18)
    doc.add_page_break()

    sec_head(doc, '1．投标函')
    title(doc, '投  标  函')
    para(doc, f"致：{PROJECT['buyer']}（招标人）：")
    para(doc, f"1．我方已仔细研究了 {PROJECT['batch_name']}（项目名称及标段）货物招标文件的全部内容，愿意以人民币（大写）{BLANK_S}（¥{BLANK_S}元）的投标总报价，以 {PROJECT['delivery_period']}（交货期或交付使用期）完成供货，并按招标文件的规定履行合同责任和义务。")
    para(doc, '2．我方承诺在招标文件规定的投标有效期内不修改、撤销投标文件。')
    para(doc, f"3．如果我方中标，将派出 {BLANK_S}（姓名）作为本项目的项目负责人。")
    para(doc, '4．如我方中标：')
    para(doc, '（1）我方承诺在收到中标通知书后，在中标通知书规定的期限内与你方签订合同；')
    para(doc, '（2）我方承诺按照招标文件规定向你方递交履约保证金；')
    para(doc, '（3）我方将严格履行本投标文件中的全部承诺和责任，并遵守招标文件中对投标人的所有规定。')
    para(doc, '5．我方在此声明，所递交的投标文件及有关资料内容完整、真实和准确，且不存在招标文件"投标人须知"中规定的任何一种不得存在的情形。')
    para(doc, '6．我方补充说明：无。')
    sign_block(doc)

    doc.add_page_break()
    sec_head(doc, '2．投标报价汇总表')
    sub_head(doc, '2.1 货物分项报价表')
    para(doc, f"项目名称：{PROJECT['batch_name']}", indent=False)
    para(doc, f"招标编号：{PROJECT['bid_no']}     报价单位：人民币万元", indent=False)
    table(doc, ['序号', '货物名称', '型号及规格', '单位', '数量', '单价', '总价', '品牌', '制造商/产地', '设备', '安装'],
          [['1', PROJECT['goods_name'], PROJECT['goods_model'], '台', PROJECT['goods_qty'],
            BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S]],
          widths=[1.0, 2.0, 5.0, 1.0, 1.0, 1.3, 1.3, 1.2, 1.8, 1.0, 1.0], font_size=8)
    para(doc, f"货物分项报价合计：{BLANK_S} 万元（含招标代理服务费，不单独立项）", align='right', indent=False)
    para(doc, '注：投标报价不得超出招标控制价，报价唯一且不得为选择性报价。', size=10.5, indent=False)

    doc.add_page_break()
    sub_head(doc, '2.2 备品备件分项报价表')
    para(doc, f"项目名称：{PROJECT['batch_name']}", indent=False)
    table(doc, ['序号', '备品备件名称', '型号及规格', '单位', '数量', '单价', '总价', '优惠百分比'],
          [[str(i + 1), BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S] for i in range(4)],
          widths=[1.2, 3.6, 3.6, 1.2, 1.4, 1.8, 1.8, 2.0])
    para(doc, f"备品备件分项报价合计：{BLANK_S} 万元", align='right', indent=False)

    doc.add_page_break()
    sub_head(doc, '2.3 专用仪器仪表及工具表')
    para(doc, f"项目名称：{PROJECT['batch_name']}", indent=False)
    table(doc, ['序号', '仪器仪表及工具名称', '型号及规格', '单位', '数量', '制造商/产地'],
          [[str(i + 1), BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S] for i in range(4)],
          widths=[1.2, 4.6, 4.0, 1.4, 1.6, 3.6])

    doc.add_page_break()
    sec_head(doc, '3．法定代表人授权委托书')
    title(doc, '法定代表人授权委托书')
    para(doc, f"致：{PROJECT['buyer']}（招标人）", indent=False)
    para(doc, f"{PROJECT['bidder']}（投标人名称）为中华人民共和国合法企业，法定地址：{PROJECT['address']}。")
    para(doc, f"{PROJECT['legal_person']}（营业执照法定代表人）特授权 {BLANK_S} 代表我方全权办理（招标项目名称：{PROJECT['batch_name']}，招标编号：{PROJECT['bid_no']}）项目的投标、谈判、签约、执行等具体工作，并签署全部有关的文件、协议及合同。")
    para(doc, '我方对被授权人签署的所有文件、协议及合同负全部责任。')
    para(doc, '在招标人或招标代理机构收到撤销本授权的通知以前，本授权书一直有效。被授权人签署的所有文件、协议和合同（在本授权书有效期内签署的）不因授权的撤销而失效。')
    para(doc, '被授权人不得转授权。')
    para(doc, '法定代表人身份证复印件：', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)
    para(doc, '被授权人身份证复印件：', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)
    para(doc, f"授权人（法定代表人）签名（章）：{BLANK_S}", indent=False)
    para(doc, f"职务：{PROJECT['legal_title']}", indent=False)
    para(doc, f"投标人：{PROJECT['bidder']}（单位公章）", indent=False)
    para(doc, f"日期：{PROJECT['date']}", indent=False)
    para(doc, '注：1．法定代表人授权委托书必须加盖公司公章，不得以"投标专用章"或任何其他印章代替。', size=10.5, indent=False)
    para(doc, '2．若被授权人有两名或两名以上，如未特别声明，则任一被授权人签署的有关文件、协议、合同或处理的相关事务均应视为有效。', size=10.5, indent=False)

    doc.add_page_break()
    sec_head(doc, '4．付款方式及质量保证期承诺书')
    para(doc, f"致：{PROJECT['buyer']}", indent=False)
    para(doc, f"我公司参加贵单位 {PROJECT['batch_name']} 货物投标，现就付款方式及质量保证期郑重承诺如下：")
    para(doc, '一、付款方式：完全响应招标文件要求，即工程整体验收合格后90天，买方向卖方支付至合同价款的90%；质保期满后所有产品设备材料无质量问题，10个工作日内买方向卖方付清余款。我方对此无任何异议。')
    para(doc, f"二、质量保证期：我方承诺对所供货物提供 {PROJECT['warranty_years']} 年质量保证期，自货物通过最终验收合格之日起计算。")
    para(doc, '三、质保期内因产品质量问题导致的故障，我方负责免费维修或更换；质保期内经我方修理或替换的部件、元件或零件，其保修期自修理或替换完成之日起重新计算。')
    para(doc, '四、质保期内我方提供7×24小时服务响应，接到故障通知后1小时内电话响应，24小时内到达现场。')
    para(doc, '特此承诺。')
    sign_block(doc)

    doc.add_page_break()
    sec_head(doc, '5．商务条款偏离表')
    para(doc, f"招标编号：{PROJECT['bid_no']}     标段名称：{PROJECT['lot_name']}", indent=False)
    table(doc, ['序号', '招标文件条目号', '招标文件的商务条款', '投标文件的商务条款', '偏差说明'],
          [
              ['1', '投标人须知前附表', '供货期：' + PROJECT['delivery_period'], PROJECT['delivery_period'], '无偏离'],
              ['2', '投标人须知前附表', '付款方式：验收合格后90天支付至90%，质保期满10个工作日内付清余款', '完全响应', '无偏离'],
              ['3', '投标人须知前附表', '偏离：仅允许正偏离，不允许负偏离', '全部无偏离或正偏离', '无偏离'],
              ['4', '投标人须知前附表', '履约保证金：按招标文件规定递交', '按招标文件规定递交', '无偏离'],
              ['5', '第四章', '质量保证期：按招标文件要求', f"质保期{PROJECT['warranty_years']}年", '正偏离'],
              ['', '', '', '', ''],
              ['', '', '', '', ''],
          ],
          widths=[1.2, 3.4, 6.6, 4.2, 1.8], font_size=9)
    para(doc, '投标人声明：针对本招标标的，除本表已列明偏差外，我们接受招标文件规定的其余全部商务条件，并承诺按照招标文件规定的商务条件提供对应产品和服务。', size=10.5)

    doc.add_page_break()
    sec_head(doc, '6．申请人基本情况')
    sub_head(doc, '6.1 基本信息')
    info = [
        ['企业全称', PROJECT['bidder'], '北京市房山区市场监督管理局'],
        ['企业简称', '兴业建达', ''],
        ['成立时间', PROJECT['found_date'], ''],
        ['注册资金', PROJECT['reg_capital'] + '万元', ''],
        ['注册所在地', PROJECT['address'], ''],
        ['厂房所在地', PROJECT['factory'], ''],
        ['法定代表人', PROJECT['legal_person'], ''],
        ['企业类别', '公司', ''],
        ['单位类型', '私营企业', ''],
        ['企业性质', '其他有限责任公司', ''],
        ['统一社会信用代码', PROJECT['credit_code'], '北京市房山区市场监督管理局'],
        ['营业执照号', PROJECT['credit_code'], ''],
        ['组织机构代码', PROJECT['credit_code'], ''],
        ['国税税务号', PROJECT['credit_code'], ''],
        ['通讯地址', '北京市房山区城关顾八路甲7号', ''],
        ['邮政编码', PROJECT['postcode'], ''],
        ['联系电话', PROJECT['tel'], ''],
    ]
    table(doc, ['信息事项', '基本内容', '核发机关机构'], info, widths=[4.0, 9.6, 3.6], font_size=9)
    para(doc, '经营范围：许可项目：道路货物运输（不含危险货物）；建设工程勘察；建设工程设计；电气安装服务；建筑劳务分包。一般项目：输配电及控制设备制造；电子元器件与机电组件设备制造；电气设备维修；智能输配电及控制设备销售；电气设备销售；仪器仪表销售；五金产品零售；计算机软硬件及辅助设备零售；汽车零配件批发；化工产品销售（不含许可类化工产品）；信息技术咨询服务；货物进出口；技术进出口；进出口代理；对外承包工程；技术服务、技术开发、技术咨询、技术交流、技术转让、技术推广；机械设备维护（不含特种设备）；机械设备租赁；非居住房地产租赁；电子元器件与机电组件设备销售。', size=10.5)
    para(doc, '6.2 附件', indent=False)
    para(doc, '（1）营业执照；（2）开户许可证；（3）企业统一社会信用代码证明；（4）一般纳税人证明材料。上述证照扫描件附后，加盖单位公章。', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    doc.add_page_break()
    sec_head(doc, '7．企业财务状况')
    para(doc, '自开标日前三个会计年度经会计师事务所出具并签章的财务审计报告（如有），包括资产负债表、现金流量表、利润表和财务情况说明书的影印件。', indent=False)
    table(doc, ['序号', '财务指标（万元）', '2025年', '2024年', '2023年', '平均'],
          [
              ['1', '注册资本金', '21000', '21000', '21000', '21000'],
              ['2', '负债总额', '4179', '4682', '3869', '4243.33'],
              ['', '资产总额', '6803', '7224', '6354', '6793.67'],
              ['', '资产负债率（%）', '61.42', '64.81', '60.89', '62.37'],
              ['3', '流动资产', '6637', '7073', '6137', '6615.67'],
              ['', '流动负债', '4179', '4382', '3569', '4043.33'],
              ['', '流动比率（%）', '158.81', '161.41', '171.95', '164.06'],
              ['', '速动比率（%）', '129.86', '123.11', '150.60', '134.52'],
              ['4', '营业利润', '50.27', '37', '49', '45.42'],
              ['', '营业收入净额', '4136.62', '5409.92', '6179.97', '5242.17'],
              ['', '营业利润率（%）', '1.22', '0.68', '1.03', '0.98'],
              ['5', '净利润', '82.44', '53', '66', '67.15'],
              ['', '平均所有者权益', '2583.27', '2515', '2304', '2467.42'],
              ['', '净资产收益率（%）', '3.19', '2.10', '2.86', '2.72'],
              ['', '科研经费投入', '237.24', '318.84', '345.88', '300.65'],
          ],
          widths=[1.2, 5.4, 2.6, 2.6, 2.6, 2.8], font_size=9)
    para(doc, '注：资产负债率＝负债总额÷资产总额×100%；流动比率＝流动资产÷流动负债；营业利润率＝营业利润÷营业收入净额×100%。', size=10.5, indent=False)
    para(doc, '（三个会计年度审计报告原件影印件附后）', indent=False)

    doc.add_page_break()
    sec_head(doc, '8．股权结构')
    table(doc, ['序号', '股东名称', '统一社会信用代码或身份证号码', '股份占比（%）'],
          [['1', '谷会军', PROJECT['credit_code'], '88'],
           ['2', '朱进松', PROJECT['credit_code'], '12'],
           ['合计', '', '', '100']],
          widths=[2.0, 5.0, 7.0, 3.2])

    doc.add_page_break()
    sec_head(doc, '9．质量管理体系认证证书以及技术认证相关证明材料')
    table(doc, ['序号', '证书名称', '证书编号', '发证机构', '有效期'],
          [['1', '质量管理体系认证证书', BLANK_S, BLANK_S, BLANK_S],
           ['2', '环境管理体系认证证书', BLANK_S, BLANK_S, BLANK_S],
           ['3', '职业健康安全管理体系认证证书', BLANK_S, BLANK_S, BLANK_S],
           ['4', '能源管理体系认证证书（如有）', BLANK_S, BLANK_S, BLANK_S],
           ['5', '售后服务认证证书（如有）', BLANK_S, BLANK_S, BLANK_S]],
          widths=[1.2, 5.6, 3.6, 3.6, 3.0])
    para(doc, '（上述证书扫描件附后，加盖单位公章）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    sec_head(doc, '10．制造许可证')
    para(doc, '（制造许可证或同等效力的资质证明文件扫描件；如产品不属于国家工业产品生产许可证目录范围，则提供产品型式试验报告及生产条件说明替代。）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    doc.add_page_break()
    sec_head(doc, '11．商务信用信息查询报告')
    para(doc, '根据招标文件要求，提供下列查询报告或截图（查询日期应在投标截止日前20天内）：', indent=False)
    table(doc, ['序号', '查询事项', '查询渠道', '是否提供'],
          [['1', '企业信用信息公示报告（含营业执照信息、列入经营异常名录信息、列入严重违法失信名单信息）', '国家企业信用信息公示系统', '是'],
           ['2', '失信被执行人名单查询', '信用中国（www.creditchina.gov.cn）', '是'],
           ['3', '诉讼及仲裁情况查询', '中国裁判文书网', '是']],
          widths=[1.2, 8.4, 5.4, 2.0], font_size=9)
    para(doc, '（查询报告及网站截图附后）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    doc.add_page_break()
    sec_head(doc, '12．投标人与招标人系统人员关系说明')
    para(doc, '截至投标截止日，本企业法人、出资人、高管中，不存在招标人系统在职、离职、退休人员及其亲属（配偶、子女及其配偶）担任职务、投资入股，或者从事、代理与原任职企业经营业务相关的经营活动。')
    para(doc, PROJECT['bidder'], align='right', indent=False)
    para(doc, PROJECT['date'], align='right', indent=False)

    sec_head(doc, '13．联合体协议书（如有）')
    para(doc, '本项目不涉及。', indent=False)

    sec_head(doc, '14．投标专用章用章说明（如有）')
    para(doc, f"致：{PROJECT['buyer']}", indent=False)
    para(doc, '我公司参加贵单位招标活动的投标文件全部使用公司公章，无投标专用章，特此说明。', indent=False)
    para(doc, f"单位名称：{PROJECT['bidder']}", indent=False)
    para(doc, f"日期：{PROJECT['date']}", indent=False)

    sec_head(doc, '15．投标保证金及投标保证信用承诺')
    para(doc, '15.1 投标保证金', indent=False)
    para(doc, f"投标保证金金额：人民币 {BLANK_S} 元；缴纳方式：{BLANK_S}（银行转账/银行保函）；缴纳凭证附后。", indent=False)
    para(doc, '15.2 投标保证信用承诺书', indent=False)
    title(doc, '投标保证信用承诺书', size=14)
    para(doc, f"致：{PROJECT['buyer']}", indent=False)
    para(doc, f"我司 {PROJECT['bidder']}（投标人名称）参加贵单位（项目名称：{PROJECT['batch_name']}，招标编号：{PROJECT['bid_no']}）投标。")
    para(doc, '我公司承诺：如在收到中标通知书后，因自身原因未能按时履行签订合同、支付代理服务费等手续，或出现应扣除投标保证金的其他情况，自愿接受以下处理，且不提出任何异议：')
    para(doc, '（1）我方同意被取消中标资格，并同意根据招标人供应商关系管理规定接受相应处理；')
    para(doc, '（2）招标人依法提起诉讼的，相关诉讼费用（包括但不限于案件受理费、律师费、申请费、差旅费等）由我公司承担。')
    sign_block(doc)

    sec_head(doc, '16．近年发生的诉讼及仲裁情况')
    para(doc, '近年我公司未发生诉讼及仲裁情况。')

    doc.add_page_break()
    sec_head(doc, '17．企业业绩')
    para(doc, '投标人近年完成的同类货物供货业绩详见技术文件"11、业绩信息应答文件"，并附供货合同关键页及发票扫描件。', indent=False)
    table(doc, ['序号', '项目名称', '建设单位', '合同金额（万元）', '合同签订时间', '备注'],
          [[str(i + 1), BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S] for i in range(5)],
          widths=[1.2, 6.0, 4.4, 2.8, 2.8, 1.8])

    doc.add_page_break()
    sec_head(doc, f"18．售后服务")
    sub_head(doc, '18.1 售后服务响应时间')
    para(doc, '我方承诺提供7×24小时全天候服务。接到故障反馈后1小时内安排专业人员电话回复，了解故障基本情况并给予初步指导；4小时内制定应急解决方案；对于紧急重大故障，8小时内技术人员抵达现场开展维修工作，确保将故障影响降到最低。')
    sub_head(doc, '18.2 售后服务团队')
    para(doc, f"我公司设有专职售后服务部门，配备售后服务人员及车辆，成员涵盖产品设计人员与富有实操经验的技术服务人员，均经过严格选拔与系统培训，具备扎实的设备专业知识与现场维修经验。服务电话：{PROJECT['tel']}。")
    sub_head(doc, '18.3 培训方案及计划')
    para(doc, '我方对买方操作、维护人员进行免费技术培训，培训内容包括设备工作原理、结构功能、操作技术、维护保养及常见故障处理，培训计划如下：', indent=False)
    table(doc, ['序号', '培训内容', '计划人数/日', '培训教师构成', '地点', '备注'],
          [['1', '设备工作原理及结构功能', '1-2', '工程师', BLANK_S, ''],
           ['2', '设备操作技术及维护保养', '1-2', '工程师', BLANK_S, ''],
           ['3', '常见故障现象及分析', '1-2', '工程师', BLANK_S, ''],
           ['4', '故障排除方法及实操', '1-2', '工程师', BLANK_S, '']],
          widths=[1.2, 6.2, 2.4, 2.6, 2.4, 2.2], font_size=9)
    sub_head(doc, '18.4 质保期内的售后服务内容及承诺')
    for line in [
        f"（1）我方对所供货物提供 {PROJECT['warranty_years']} 年质量保证期，自货物通过最终验收合格之日起计算；",
        '（2）质保期内因产品质量问题导致的故障，免费维修或更换；',
        '（3）提供7×24小时服务，1小时内电话响应，24小时内到达现场，紧急情况下8小时内到达现场；',
        '（4）每季度进行不少于一次的现场巡检，质保期满前对设备进行一次全面保养；',
        '（5）建立备品备件库，保证常用备品备件及时供应；',
        '（6）质保期内修理或替换的部件、元件或零件，保修期自修理或替换完成之日起重新计算；',
        '（7）提供软件免费升级服务，每年进行客户回访并提交书面报告；',
        '（8）质保期内保修服务发生的全部物质损耗和人员费用由我方承担。',
    ]:
        para(doc, line, indent=False)
    sub_head(doc, '18.5 质保期满后的售后服务内容及承诺')
    para(doc, '质保期满后，如买方委托我方继续维保，我方提供维保清包、大包两种服务，其范围、内容、价格如下：', indent=False)
    table(doc, ['维保方式', '服务范围', '服务内容', '价格（元/年）'],
          [['清包', BLANK_S, BLANK_S, BLANK_S],
           ['大包', BLANK_S, BLANK_S, BLANK_S]],
          widths=[2.6, 5.0, 6.0, 3.0])
    para(doc, '质保期满后，我方继续以优惠价格提供备品备件、技术支持及维修服务，并终身提供技术咨询。')

    doc.add_page_break()
    sec_head(doc, '19．绿色低碳与科研创新等属性材料（如有）')
    para(doc, '19.1 绿色发展规划及管理体系认证', indent=False)
    para(doc, '我公司建立绿色发展管理制度，推行节能降耗、清洁生产与绿色供应链管理，产品设计优先选用低损耗、低噪声、环保型材料；已取得质量、环境、职业健康安全等管理体系认证（详见本章第9节）。', indent=False)
    para(doc, '19.2 科研创新', indent=False)
    para(doc, '（1）创新成果：新技术新产品认证证书、科技进步奖项等（扫描件附后）；', indent=False)
    para(doc, '（2）创新激励机制：设有研发项目立项、成果转化奖励及技术人员晋升通道；', indent=False)
    para(doc, '（3）研发团队规模：详见技术文件"10、技术实力"；', indent=False)
    para(doc, '（4）科研经费投入：近三年研发投入详见本章第7节财务指标表。', indent=False)
    para(doc, '19.3 数智化及其他认定', indent=False)
    para(doc, '（高新技术企业、专精特新企业、安全生产标准化、专利及软件著作权等证书扫描件附后。）', indent=False)

    doc.add_page_break()
    sec_head(doc, '20．其他商务资料')
    para(doc, '（1）开票信息；（2）投标人认为有必要提供的其他商务材料。', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    out = os.path.join(PROJECT['out_dir'], PROJECT['biz_file'])
    doc.save(out)
    return out


# ============================ 技术文件 ============================

def build_technical():
    doc = new_doc('技术部分')
    cover(doc, '技术部分')

    # 1 技术参数响应表
    title(doc, '1．技术参数响应表')
    sub_head(doc, '1.1 项目货物技术特性逐条逐项应答表')
    para(doc, f"项目名称：{PROJECT['batch_name']}     货物名称：{PROJECT['goods_name']}", indent=False)
    rows = [
        ['1', '最高温度', '℃', '40', BLANK_S],
        ['2', '最低温度', '℃', '-20', BLANK_S],
        ['3', '最高日平均气温', '℃', '35', BLANK_S],
        ['4', '海拔高度', 'm', '≤1000', BLANK_S],
        ['5', '离地面高10m处维持10min的平均最大风速', 'm/s', '35', BLANK_S],
        ['6', '使用环境', '/', '室内、外', BLANK_S],
        ['7', '变压器型号', '/', 'SCB11', BLANK_S],
        ['8', '铁心材质', '/', '冷轧取向硅钢片', BLANK_S],
        ['9', '绕组结构', '/', '环氧浇注包封式', BLANK_S],
        ['10', '高压绕组额定电压', 'kV', '10', BLANK_S],
        ['11', '低压绕组额定电压', 'kV', '0.4', BLANK_S],
        ['12', '联结组别', '/', 'Dyn11', BLANK_S],
        ['13', '额定容量', 'kVA', '1000', BLANK_S],
        ['14', '短路阻抗', '%', '按招标文件技术参数表', BLANK_S],
        ['15', '调压方式/位置', '/', '无励磁调压，高压侧', BLANK_S],
        ['16', '调压范围', '/', '±2×2.5%', BLANK_S],
        ['17', '冷却方式', '/', 'AN/AF', BLANK_S],
        ['18', '绝缘耐热等级', '/', 'F级及以上', BLANK_S],
        ['19', '局部放电水平', 'pC', '≤10', BLANK_S],
        ['20', '高压绕组雷电全波冲击电压（峰值）', 'kV', '75', BLANK_S],
        ['21', '高压绕组雷电截波冲击电压（峰值）', 'kV', '85', BLANK_S],
        ['22', '高压绕组额定短时工频耐受电压（有效值）', 'kV', '35', BLANK_S],
        ['23', '低压绕组额定短时工频耐受电压（有效值）', 'kV', '5', BLANK_S],
        ['24', '绕组平均温升（F级）', 'K', '100', BLANK_S],
        ['25', '绕组平均温升（H级）', 'K', '125', BLANK_S],
        ['26', '空载损耗', 'kW', '按招标文件技术参数表，不得有正偏差', BLANK_S],
        ['27', '空载电流', '%', '按招标文件技术参数表', BLANK_S],
        ['28', '负载损耗', 'kW', '按招标文件技术参数表，不得有正偏差', BLANK_S],
        ['29', '噪声水平（声功率级）', 'dB', '按招标文件技术参数表', BLANK_S],
        ['30', '轨距', 'mm', '按招标文件技术参数表', BLANK_S],
        ['31', '外壳材质及厚度', '/', '2mm厚304不锈钢', BLANK_S],
        ['32', '防护等级', '/', '≥IP20', BLANK_S],
        ['33', '配套装置', '/', '温控装置、冷却风机、配变超温远程告警装置', BLANK_S],
        ['34', '进线方式', '/', '下进线，带不锈钢外壳', BLANK_S],
        ['35', '能效等级', '/', '满足GB 20052现行能效限定值', BLANK_S],
    ]
    table(doc, ['序号', '参数名称', '单位', '项目需求或表述', '投标人保证值'],
          rows, widths=[1.2, 6.4, 1.6, 5.6, 2.6], font_size=9)
    para(doc, '应答：满足招标要求。', indent=False)

    doc.add_page_break()
    sub_head(doc, '1.2 组件材料配置表')
    table(doc, ['序号', '名称', '单位', '型式、规格（项目需求值）', '数量', '投标人保证值'],
          [
              ['1', '干式变压器本体', '台', 'SCB11-1000/10，Dyn11', PROJECT['goods_qty'], BLANK_S],
              ['2', '温度控制装置', '套', '随本体配套，具备超温告警及跳闸输出', PROJECT['goods_qty'], BLANK_S],
              ['3', '冷却风机', '套', '随本体配套，温控自动启停', PROJECT['goods_qty'], BLANK_S],
              ['4', '不锈钢外壳', '套', '2mm厚304不锈钢，防护等级≥IP20', PROJECT['goods_qty'], BLANK_S],
              ['5', '超温远程告警装置', '套', '配变超温远程告警', PROJECT['goods_qty'], BLANK_S],
              ['6', '铭牌及标识', '套', '符合GB 1094.1规定', PROJECT['goods_qty'], BLANK_S],
              ['7', '产品说明书', '本', '随货提供', '1', '满足要求'],
              ['8', '产品合格证', '份', '随货提供', '1', '满足要求'],
              ['9', '出厂试验报告', '份', '随货提供', '1', '满足要求'],
          ],
          widths=[1.2, 3.6, 1.6, 6.8, 1.8, 2.4], font_size=9)

    doc.add_page_break()
    title(doc, '2．技术规格书')
    sub_head(doc, '2.1 概述')
    para(doc, f"本技术规格书适用于{PROJECT['batch_name']}货物：{PROJECT['goods_name']} {PROJECT['goods_model']}，共 {PROJECT['goods_qty']} 台。产品采用节能环保型、低损耗、低噪声设计，接线组别Dyn11，配温控装置和冷却风机，带2mm厚304不锈钢金属外壳，防护等级不低于IP20，并设置配变超温远程告警装置，下进线。")
    sub_head(doc, '2.2 执行标准')
    for s in ['GB 1094.11《电力变压器 第11部分：干式变压器》',
              'GB/T 10228《干式电力变压器技术参数和要求》',
              'GB 20052《电力变压器能效限定值及能效等级》',
              'GB 1094.1、GB 1094.2、GB 1094.3、GB 1094.5 电力变压器系列标准',
              '招标文件规定的居住区供配电设施建设标准及501号文']:
        para(doc, s, indent=False)
    para(doc, '上述标准均采用最新有效版本；标准之间不一致时，按较严者执行。')
    sub_head(doc, '2.3 主要技术参数')
    table(doc, ['序号', '参数名称', '单位', '投标人保证值'],
          [['1', '额定容量', 'kVA', '1000'],
           ['2', '额定电压比', 'kV', BLANK_S],
           ['3', '短路阻抗', '%', BLANK_S],
           ['4', '空载损耗', 'kW', BLANK_S],
           ['5', '负载损耗', 'kW', BLANK_S],
           ['6', '空载电流', '%', BLANK_S],
           ['7', '噪声水平（声功率级）', 'dB', BLANK_S],
           ['8', '绕组平均温升', 'K', BLANK_S],
           ['9', '局部放电水平', 'pC', BLANK_S],
           ['10', '轨距', 'mm', BLANK_S]],
          widths=[1.6, 7.4, 2.4, 4.6])
    sub_head(doc, '2.4 主要部件与结构')
    for line in [
        '（1）铁心：采用冷轧取向硅钢片，多级阶梯接缝，铁心表面涂覆防护漆，降低空载损耗与噪声。',
        '（2）绕组：高、低压绕组采用环氧树脂浇注包封式结构，绝缘耐热等级F级及以上，具备良好的防潮、阻燃与抗短路能力。',
        '（3）外壳：2mm厚304不锈钢外壳，防护等级不低于IP20，结构便于吊装、运输与检修，下进线。',
        '（4）温控与风机：配温度控制装置和冷却风机，按温度自动启停，并设置配变超温远程告警装置。',
        '（5）调压：无励磁调压，调压位置在高压侧，调压范围±2×2.5%。',
        '（6）铭牌：按GB 1094.1规定设置铭牌，标明型号、容量、电压比、联结组别、阻抗电压、绝缘水平等内容。',
    ]:
        para(doc, line, indent=False)
    sub_head(doc, '2.5 质量保证资料')
    para(doc, '随货提供产品合格证、出厂试验报告、使用说明书、主要原材料及外购件质量证明文件等技术资料，一式三份。')

    doc.add_page_break()
    title(doc, '3．货物的制造及验收标准')
    para(doc, '一、制造标准：投标货物的设计、制造与检验执行GB 1094.11、GB/T 10228、GB 20052及招标文件规定的居住区供配电设施建设标准和501号文，采用最新有效版本。')
    para(doc, '二、出厂检验：每台产品出厂前完成绕组直流电阻测量、电压比测量及联结组标号检定、绝缘电阻测量、外施耐压试验、感应耐压试验、空载损耗及空载电流测量、负载损耗及短路阻抗测量、局部放电测量、噪声测量等全部出厂试验项目，并出具出厂试验报告，试验合格后方可出厂。')
    para(doc, '三、型式试验：提供有效的产品型式试验报告，试验项目覆盖招标文件技术参数表全部要求。')
    para(doc, '四、现场验收：货物运抵现场后配合买方进行开箱检验（外观、铭牌、数量、随货文件核对）；安装完成后按国家标准进行现场交接试验，空载损耗及负载损耗不得有正偏差；验收合格后出具验收报告并办理移交。')
    para(doc, '五、不合格品处理：验收中发现不符合合同约定的，我方负责免费更换或修复，直至验收合格，由此发生的费用由我方承担。')

    doc.add_page_break()
    title(doc, '4．制造工艺')
    para(doc, '本企业保障提升产品性能质量的主要工艺及特点如下：', indent=False)
    table(doc, ['工艺环节名称', '主要关键措施', '保障产品性能质量的作用'],
          [
              ['原材料控制', '硅钢片、电磁线、环氧树脂、绝缘件等主要原材料实行合格供方目录管理，进厂逐批检验，保留材质证明与检验记录', '从源头保证损耗、绝缘及机械性能满足设计要求'],
              ['铁心制作', '数控纵剪、阶梯接缝叠装，铁心柱绑扎紧固，表面涂覆防锈漆，控制叠片系数与接缝间隙', '降低空载损耗与噪声，保证铁心机械强度'],
              ['绕组绕制', '箔式/线绕式数控绕制，张力恒定控制，层间绝缘按图纸设置，绕组尺寸逐只检测', '保证绕组直流电阻平衡、抗短路能力与绝缘裕度'],
              ['环氧浇注', '真空浇注、真空脱气，按固化曲线分段升温固化，浇注件逐只进行局部放电检测', '消除浇注件气泡与内应力，控制局部放电水平'],
              ['器身装配', '器身与铁心、绝缘件按工艺卡装配，紧固件力矩按标准控制，引线绝缘距离复核', '保证装配精度与绝缘距离，提升运行可靠性'],
              ['真空干燥', '器身真空干燥处理，控制含水量与干燥温度曲线，干燥后即时浸漆/浇注', '降低绝缘含水率，提升绝缘电阻与耐压水平'],
              ['总装配', '外壳、温控装置、冷却风机、超温告警装置装配，铭牌与接线标识核对', '保证成套供货完整性及防护等级要求'],
              ['出厂试验', '按GB 1094.11完成全部出厂试验项目，试验数据自动采集并出具报告', '全面校验产品电气性能，确保交付产品合格'],
          ],
          widths=[3.4, 8.0, 4.6], font_size=9)
    para(doc, '编制说明：本表概要填写保障提升产品性能质量的主要工艺及其特点，涵盖产品设计、原材料控制、制造过程控制等环节。', size=10.5, indent=False)

    doc.add_page_break()
    title(doc, '5．生产及试验设备')
    para(doc, '5.1 生产装备', indent=False)
    table(doc, ['序号', '设备名称', '设备型号', '数量', '制造商/原产地', '保障产品工艺质量的作用'],
          [
              ['1', '绕线机', 'RX-1', '1', '廊坊硕乐机械设备有限公司', '绕组绕制'],
              ['2', '箔绕机（卧式绕线机）', 'RX-3', '1', '廊坊硕乐机械设备有限公司', '箔式绕组绕制'],
              ['3', '真空浇注设备', 'DJY-50', '1', '廊坊硕乐机械设备有限公司', '环氧树脂真空浇注'],
              ['4', '干燥炉（真空干燥罐）', 'VDH-4000', '1', '廊坊硕乐机械设备有限公司', '器身真空干燥'],
              ['5', '数控转塔冲床', 'HPE-3058', '1', '廊坊德贝森机床制造有限公司', '外壳及结构件冲孔'],
              ['6', '数控折弯机', 'PB-250-3100', '1', '天津泰莱电力设备技术有限公司', '外壳及结构件折弯'],
              ['7', '氩弧焊机', 'WSME-500', '1', '石家庄山大华天工贸有限公司', '不锈钢外壳焊接'],
              ['8', '起重机', 'MG-20', '1', '文安县朋力机械设备有限公司', '器身及整机吊运'],
          ],
          widths=[1.2, 4.4, 2.6, 1.4, 5.0, 3.4], font_size=9)
    para(doc, '5.2 试验设备', indent=False)
    table(doc, ['序号', '设备名称', '设备型号', '数量', '用途'],
          [
              ['1', '变压器试验测控台', 'BYQ-35', '1', '空载、负载及变比试验'],
              ['2', '冲击电压测量系统', 'HYCJ-1', '1', '雷电冲击电压试验'],
              ['3', '三相变频机组', 'WFZTW-100', '1', '感应耐压试验电源'],
              ['4', '局部放电测试仪', BLANK_S, '1', '局部放电测量'],
              ['5', '声级计', BLANK_S, '1', '噪声测量'],
              ['6', '直流电阻测试仪', BLANK_S, '1', '绕组直流电阻测量'],
          ],
          widths=[1.2, 5.0, 3.4, 1.6, 6.8], font_size=9)

    doc.add_page_break()
    title(doc, '6．试验报告或检测报告')
    table(doc, ['序号', '货物名称', '规格型号', '试验项目', '试验结论', '检测机构', '有效期限', '报告编号', '出具日期'],
          [['1', PROJECT['goods_name'], 'SCB11-1000/10', '型式试验', '合格', BLANK_S, BLANK_S, BLANK_S, BLANK_S],
           ['2', PROJECT['goods_name'], 'SCB11-1000/10', '例行（出厂）试验', '合格', BLANK_S, '长期', BLANK_S, BLANK_S]],
          widths=[1.0, 2.6, 3.0, 2.4, 1.4, 3.0, 1.8, 2.6, 2.2], font_size=8)
    para(doc, '编制说明：规格型号为试验报告载明的产品型号；试验结论按报告数据填写；有效期限按证书实际填写，无期限的填写"长期"。', size=10.5, indent=False)
    para(doc, '（型式试验报告及检测报告扫描件附后）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    doc.add_page_break()
    title(doc, '7．产品样本及图纸')
    para(doc, '7.1 产品样本', indent=False)
    para(doc, '（投标产品样本、使用说明书扫描件附后）', indent=False)
    para(doc, '7.2 图纸', indent=False)
    para(doc, '（产品外形及安装尺寸图、基础图附后；本项目无特殊图纸要求。）', indent=False)
    para(doc, '＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿', align='center', indent=False)

    title(doc, '8．货物包装和运输方案')
    para(doc, '一、包装：产品采用符合长途运输要求的包装方式，外壳表面覆保护膜，附件及随机文件用防潮袋封装并固定于箱内；包装外部标明项目名称、货物名称、型号规格、数量、重量及"向上""防潮""小心轻放"等标识。')
    para(doc, '二、运输：采用汽车运输，装车前检查车辆技术状况，货物在车厢内可靠固定、重心合理，采取防雨、防潮、防震、防碰撞措施；运输途中通过车辆定位系统跟踪，确保按计划送达买方指定交货地点。')
    para(doc, '三、装卸与交接：装卸使用起重设备配合专用吊具，轻吊轻放，严禁碰撞外壳；货物到达后配合买方开箱验收，经买方确认后凭交接单完成交接。')
    para(doc, '四、风险控制：运输前办理货物运输保险；制定运输应急预案，发生延误或损坏时24小时内启动补货或修复程序。')

    doc.add_page_break()
    title(doc, '9．投标货物的调试等方案')
    sub_head(doc, '9.1 组织机构')
    para(doc, '成立由项目负责人、技术负责人、安装调试工程师及安全员组成的项目服务组，负责本项目供货组织、安装指导、调试及验收配合工作。')
    sub_head(doc, '9.2 人员配备')
    table(doc, ['岗位', '姓名', '职称/资格', '主要职责'],
          [['项目负责人', BLANK_S, BLANK_S, '全面负责项目组织协调'],
           ['技术负责人', BLANK_S, BLANK_S, '技术方案、调试及技术问题处理'],
           ['安装调试工程师', BLANK_S, BLANK_S, '现场安装指导与调试'],
           ['安全员', BLANK_S, BLANK_S, '现场作业安全监督']],
          widths=[3.6, 3.0, 3.6, 5.8])
    sub_head(doc, '9.3 安装指导说明书（要点）')
    for line in [
        '（1）安装前检查：核对产品铭牌与合同一致，检查外壳、套管、温控装置外观完好，核对基础尺寸与轨距；',
        '（2）就位与固定：按设计位置就位，变压器本体与基础可靠固定，安装水平度符合要求；',
        '（3）接线：按铭牌及接线图完成高压、低压侧接线，相序正确，接地可靠，接地电阻符合规范；',
        '（4）外壳安装：外壳与本体间距满足通风散热要求，防护等级不低于IP20，门锁及联锁功能正常；',
        '（5）温控与风机：接入温控装置电源，校验超温告警及跳闸定值，风机转向及启停逻辑正确；',
        '（6）送电前检查：绝缘电阻测量合格，螺栓紧固力矩复核，现场清理完毕。',
    ]:
        para(doc, line, indent=False)
    sub_head(doc, '9.4 调试说明书（要点）')
    for line in [
        '（1）空载冲击合闸试验：按规范进行五次空载冲击合闸，观察有无异常声响应及保护动作；',
        '（2）空载运行测试：测量空载电流、空载损耗及三相电压平衡情况；',
        '（3）带负载运行测试：投入负载运行，监测温升、噪声及振动，记录运行数据；',
        '（4）温控功能试验：模拟超温工况，校验告警、风机启动及跳闸功能；',
        '（5）超温远程告警试验：模拟超温信号，验证远程告警上传功能；',
        '（6）调试记录：形成调试记录并经买方确认，作为验收依据。',
    ]:
        para(doc, line, indent=False)
    sub_head(doc, '9.5 时间、质量、安全控制措施')
    para(doc, '按合同约定工期组织供货与调试，编制进度计划并每周跟踪；调试全过程执行质量检查制度，关键工序经买方确认后方可进入下一道工序；作业人员持证上岗，严格执行安全操作规程和现场管理规定，办理作业许可手续。')
    sub_head(doc, '9.6 紧急故障免费备品备件安装调试承诺')
    para(doc, '我方承诺在质保期内，因产品质量问题导致紧急故障时，免费提供所需备品备件并负责安装调试，不再向买方收取任何费用；接到通知后按要求时限到达现场处理。')
    sub_head(doc, '9.7 需买方配合的工作和提供的条件')
    para(doc, '提供设备安装场地及吊装条件、试验电源及临时用电、现场安全管理配合、必要的通道及作业面，并指定现场联系人。')

    doc.add_page_break()
    title(doc, '10．技术实力')
    sub_head(doc, '10.1 人员构成')
    table(doc, ['项目', '总人数', '管理人员', '设计研发', '技术工人', '高级职称', '中级职称', '初级职称'],
          [['人数（人）', '97', '12', BLANK_S, '45', '3', '7', '30']],
          widths=[2.0, 1.8, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0], font_size=9)
    sub_head(doc, '10.2 设计软件及图纸')
    table(doc, ['类别', '名称/型号', '来源', '升级方式'],
          [['设计软件', BLANK_S, BLANK_S, BLANK_S],
           ['设计图纸', BLANK_S, BLANK_S, BLANK_S]],
          widths=[3.0, 5.4, 4.6, 4.0])
    sub_head(doc, '10.3 主要专利')
    table(doc, ['序号', '专利名称', '权属人', '专利号', '出具日期', '颁发机构', '应用产品'],
          [['1', '一种电网中的电流测量方法及其装置', '谷会军', 'ZL2021104270226', '2022年9月', '国家知识产权局', '电气设备'],
           ['2', '一种基于智能传感器的高压开关柜电弧故障诊断系统', '谷会军', 'ZL202511735201.0', '2026年2月27日', '国家知识产权局', '电气设备']],
          widths=[1.0, 5.6, 1.8, 3.0, 2.4, 2.6, 1.8], font_size=8)
    para(doc, '（专利证书、高新技术企业证书、软件著作权证书等扫描件附后。）', indent=False)

    doc.add_page_break()
    title(doc, '11．业绩信息应答文件')
    para(doc, '按招标文件要求提供有效的业绩证明文件，业绩材料按时间顺序依次填入下表。')
    para(doc, '业绩汇总表所填内容与合同业绩证明材料须保持一致，并保证汇总表数据的真实性及准确性（物资名称、合同签订时间、发票开具时间、发票开具物资数量、发票金额）。', indent=False)
    table(doc, ['序号', '产品型式', '工程名称', '数量（单位）或金额（万元）', '投运时间', '联系人及电话', '备注'],
          [['1', '隔离变压器', '国网湖北电力有限公司', '22.5万', '2026年', '涂友国 027-82526368', ''],
           ['2', '箱式变电站（含变压器）', '国网吉林白城城郊供电公司平安66kV变电站2号主变间隔改造移动变电站，AC10kV采购合同', '103万', '2023年', '陈光远 18844669499', ''],
           ['3', '箱式变电站（含变压器）', '国网吉林前郭尔罗斯蒙古族自治县供电公司种畜场66kV变电站2号主变间隔改造移动变电站，AC10kV采购合同', '103万', '2023年', '仪丽龙 15904383777', ''],
           ['4', BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S, ''],
           ['5', BLANK_S, BLANK_S, BLANK_S, BLANK_S, BLANK_S, '']],
          widths=[1.0, 2.6, 6.6, 3.0, 1.6, 3.6, 1.2], font_size=8)
    para(doc, '编制说明：', size=10.5, indent=False)
    para(doc, '1．业绩证明材料须涵盖供货单位、用户、产品规格型号、供货数量及价格等信息；', size=10.5, indent=False)
    para(doc, '2．仅提供合同关键页（合同封面和签署页）及发票扫描件，不需提供整个合同文本；', size=10.5, indent=False)
    para(doc, '3．业绩证明材料编号须与汇总表序号一致，合同与发票一一对应并编制在一起；', size=10.5, indent=False)
    para(doc, '4．业绩时间以发票开具时间为准，业绩金额以发票金额为准。', size=10.5, indent=False)
    para(doc, '（业绩证明材料：合同关键页及发票扫描件，按序号1、2、3……顺序装订）', indent=False)

    doc.add_page_break()
    title(doc, '12．配送方案及技术服务保障')
    sub_head(doc, '12.1 配送方案')
    para(doc, '（1）接到买方发货指令后，根据库存情况生成发货单，由调度员安排车辆与人员；')
    para(doc, '（2）出库前核对货物型号、数量、随机文件及包装状态，办理出库手续；')
    para(doc, '（3）按货物属性合理装载，重下轻上，防震防倾倒，装车完毕核对送货单；')
    para(doc, '（4）运输途中通过车辆定位系统实时跟踪，异常情况即时上报；')
    para(doc, '（5）到货后配合买方清点验收，凭回单确认交付。')
    sub_head(doc, '12.2 技术服务保障')
    para(doc, '提供安装指导、调试配合、运行培训、技术咨询等全过程技术服务；设立项目专属联系人，接到技术问题后1小时内响应，必要时24小时内派员到场。')
    sub_head(doc, '12.3 质量与售后衔接')
    para(doc, f"质保期为 {PROJECT['warranty_years']} 年，质保期内因产品质量问题免费维修或更换，具体售后服务承诺详见商务文件\"18、售后服务\"。")

    doc.add_page_break()
    title(doc, '13．技术偏差表')
    para(doc, f"招标编号：{PROJECT['bid_no']}     标段名称：{PROJECT['lot_name']}", indent=False)
    table(doc, ['序号', '偏差事项', '招标文件要求', '投标文件响应', '偏差说明'],
          [['1', '所有条目', '所有条款', '所有文件', '无偏差'],
           ['', '', '', '', ''],
           ['', '', '', '', ''],
           ['', '', '', '', ''],
           ['', '', '', '', '']],
          widths=[1.2, 3.4, 4.6, 4.6, 2.4])
    para(doc, '投标人声明：针对本招标标的，除本表已列明偏差外，我们接受招标文件规定的其余全部技术条件，并承诺按照招标文件规定的技术条件提供对应产品和服务。', size=10.5)

    doc.add_page_break()
    title(doc, '14．其他技术内容')
    para(doc, '14.1 技术详评应答', indent=False)
    table(doc, ['序号', '评审要素', '评审细则', '投标人响应'],
          [['1', '技术响应（25分）', '技术参数全部满足招标要求得基本分15分；短路阻抗、空载损耗、负载损耗、噪声水平、温升限值、局部放电水平每优于一项加2分，满分25分', '满足招标要求，详见"1、技术参数响应表"'],
           ['2', '安装及调试方案（10分）', '干式变压器标准安装指导说明书4分；产品调试说明书4分；紧急故障免费备品备件安装调试2分', '满足招标要求，详见"9、投标货物的调试等方案"'],
           ['3', '业绩（5分）', '2017年1月1日以来单项合同金额20万元及以上的干式变压器供货业绩，每个1分，最高5分', '满足招标要求，详见"11、业绩信息应答文件"']],
          widths=[1.2, 3.8, 7.0, 4.2], font_size=9)
    para(doc, '14.2 其他说明', indent=False)
    para(doc, '（1）投标产品满足招标文件技术参数表全部要求，空载损耗及负载损耗无正偏差；', indent=False)
    para(doc, '（2）投标产品型式试验报告、出厂试验报告等质量证明文件齐全；', indent=False)
    para(doc, '（3）投标人认为需要加以说明的其他技术内容：无。', indent=False)

    out = os.path.join(PROJECT['out_dir'], PROJECT['tech_file'])
    doc.save(out)
    return out


if __name__ == '__main__':
    os.makedirs(PROJECT['out_dir'], exist_ok=True)
    b = build_business()
    t = build_technical()
    print('SAVED:', b)
    print('SAVED:', t)
