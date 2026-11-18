# -*- coding: utf-8 -*-
"""生成企业基础信息数据资产清单 inventory.json"""
import json, os, collections

WORK = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(WORK), 'outputs')
os.makedirs(OUT, exist_ok=True)

ip = json.load(open(os.path.join(WORK, 'ip_parsed.json'), encoding='utf-8'))

SRC = {
    'gsxt': '2-企业信用数据/1-国家企业信用信息公示系统.docx',
    'creditcn': '2-企业信用数据/2-信用中国.docx',
    'wenshu': '2-企业信用数据/3-中国裁判文书网.docx',
    'zxgk': '2-企业信用数据/4-中国执行信息公开网.docx',
    'plap': '2-企业信用数据/5-军队采购网.docx',
    'ymzec': '2-企业信用数据/6-云梦泽智慧平台.docx',
    'ip_all': '3-企业知识产权/企业知识产权_20260929182715.docx',
    'ip_rel': '3-企业知识产权/企业知识产权相关数据.docx',
    'ip_stat': '3-企业知识产权/知识产权数据统计表格.docx',
    'ip_inv': '3-企业知识产权/发明专利证书.docx',
    'ip_um': '3-企业知识产权/实用新型专利证书.docx',
    'ip_sw': '3-企业知识产权/软著证书.docx',
    'q_sum': '4-企业资质与证书/企业资质与证书.docx',
    'a_sum': '5-企业奖项与证书/企业奖项与证书.docx',
}


def q(n, name):
    return '4-企业资质与证书/%02d-%s.docx' % (n, name)


def a(n, name):
    return '5-企业奖项与证书/%02d-%s.docx' % (n, name)


def dp(field, value, source, location, evidence, confidence, status, usage, note=None):
    d = {'field': field, 'value': value, 'source_file': source,
         'source_location': location, 'evidence_type': evidence,
         'confidence': confidence, 'status': status, 'bid_usage': usage}
    if note:
        d['note'] = note
    return d


profile = [
    dp('企业名称', '北京兴业建达电气有限公司', SRC['gsxt'], '05.jpg（企业信用信息报告 照面信息）',
       'ocr', 'high', 'confirmed', '投标函/封面/资格审查表/所有声明函抬头',
       '另在专利证书、软著证书、ISO 认证证书、云梦泽平台中多次出现，可交叉印证'),
    dp('统一社会信用代码', '91110111679635087L', SRC['gsxt'], '05.jpg（照面信息）',
       'ocr', 'high', 'confirmed', '资格审查表/投标函/各类承诺函',
       '公示系统原图清晰；环境/服务认证证书 OCR 亦为 91110111679?5087L，缺位处与之一致'),
    dp('法定代表人', '谷会军', SRC['gsxt'], '05.jpg、06.jpg（主要人员信息）',
       'ocr', 'high', 'confirmed', '投标函/法定代表人身份证明/授权委托书',
       '专利发明人、诚信企业家证书亦出现同名'),
    dp('企业类型', '其他有限责任公司', SRC['gsxt'], '05.jpg', 'ocr', 'high', 'confirmed', '资格审查表'),
    dp('注册资本', '21000 万元人民币', SRC['gsxt'], '05.jpg', 'ocr', 'medium', 'confirmed',
       '资格审查表（注册资本门槛核对）'),
    dp('成立日期', '2008-08-21', SRC['gsxt'], '05.jpg', 'ocr', 'high', 'confirmed',
       '资格审查表（成立年限门槛）'),
    dp('营业期限', '2008-08-21 至 2038-08-20', SRC['gsxt'], '05.jpg', 'ocr', 'high', 'confirmed',
       '资格审查表'),
    dp('核准日期', '2025-08-29', SRC['gsxt'], '05.jpg', 'ocr', 'medium', 'confirmed', '企业简介'),
    dp('登记机关', '北京市房山区市场监督管理局', SRC['gsxt'], '05.jpg', 'ocr', 'high', 'confirmed',
       '资格审查表'),
    dp('登记状态', '存续（在营、开业、在册）', SRC['gsxt'], '05.jpg', 'ocr', 'high', 'confirmed',
       '资格审查表'),
    dp('住所（注册地址）', '北京市房山区阎村镇肖庄村西甲1号-2号', SRC['gsxt'], '05.jpg',
       'ocr', 'high', 'confirmed', '投标函/资格审查表/合同签订地址',
       '与 12-服务认证证书"注册地址"一致；但与 ISO 三体系证书载明的"住所地址：北京市房山区德润南路9号院3号楼3层398"不一致，需确认以哪个为准'),
    dp('办公地址', '北京市房山区马各庄工业园区顾八路甲7号', q(12, '服务认证证书'),
       '01.png（办公地址/服务地址）', 'ocr', 'medium', 'to_verify',
       '投标函送达地址/售后服务方案', '08/09/10 号 ISO 证书写为"马各庄工业区顾八路7号/甲7号"，措辞不一'),
    dp('经营范围', '许可项目：道路货物运输（不含危险货物）；建设工程勘察；建设工程设计；电气安装服务；'
       '建设工程施工；建筑劳务分包。一般项目：输配电及控制设备制造；电子元器件与机电组件设备制造；'
       '电气设备修理；智能输配电及控制设备销售；电子元器件批发；机械设备销售；电气设备销售；'
       '家用电器销售；电子产品销售；仪器仪表销售；五金产品零售；计算机软硬件及辅助设备零售；'
       '汽车零配件批发；化工产品销售（不含许可类化工产品）；信息技术咨询服务；货物进出口；'
       '技术进出口；进出口代理；对外承包工程；技术服务、技术开发、技术咨询、技术交流、技术转让、'
       '技术推广；电子、机械设备维护（不含特种设备）；机械设备租赁；非居住房地产租赁；'
       '电子元器件与机电组件设备销售。', SRC['gsxt'], '05.jpg', 'ocr', 'medium', 'to_verify',
       '企业简介/经营范围响应表', 'OCR 长文本，标点与个别字词需按营业执照原件复核'),
    dp('股东信息', '朱进松、谷会军（均为自然人股东；出资额、出资比例标注为"非公示项"）',
       SRC['gsxt'], '05.jpg（股东及出资信息）', 'ocr', 'medium', 'to_verify',
       '企业简介（股权结构）', '出资额与比例在公示系统中不公开，如需填写须另取公司章程或工商档案'),
    dp('主要人员', '谷会军（执行董事、经理）；李庭庭（财务负责人）', SRC['gsxt'], '06.jpg',
       'ocr', 'medium', 'to_verify', '项目管理机构/企业简介'),
    dp('信用报告出具时间', '2026-03-01 14:23:05', SRC['gsxt'], '04.jpg（报告封面）', 'ocr',
       'high', 'confirmed', '资格审查（查询时效性）',
       '招标常要求查询日期在投标截止日前 7 天或 20 天内，此报告已超出时效，投标前须重新查询'),
]

credit = [
    dp('国家企业信用信息公示系统查询结果', '行政处罚、经营异常、严重违法失信、抽查检查、司法协助、'
       '动产抵押登记信息均为"暂无"', SRC['gsxt'], '06.jpg', 'ocr', 'medium', 'to_verify',
       '无重大违法记录声明/信用承诺函', '需确认是否覆盖企业全部主体及查询日期'),
    dp('公共信用信息报告（信用中国）', '报告编号 202603251515403602v019；版本号 V2.0；'
       '出具机构 国家公共信用和地理空间信息中心；报告生成日期 2026-03-25',
       SRC['creditcn'], '01.png（报告封面）', 'ocr', 'medium', 'confirmed',
       '资格审查（信用报告）', '报告已过期（招标常要求 7/20 天内），需重新下载'),
    dp('信用中国报告主体', '北京兴业建达电气有限公司（统一社会信用代码 OCR 为 91110111679?5087L，'
       '缺位与 91110111679635087L 吻合）', SRC['creditcn'], '02.png', 'ocr', 'high', 'confirmed',
       '资格审查（信用报告）'),
    dp('涉诉记录（中国裁判文书网）', '全文检索企业名称，页面显示"共检索到 0 条文书"',
       SRC['wenshu'], '01.png/02.png', 'ocr', 'medium', 'to_verify',
       '无诉讼声明/信用承诺函', 'OCR 对数字识别较弱，"0"需以截图原件确认；且缺查询日期'),
    dp('失信被执行人（中国执行信息公开网）', '仅截取到网站首页，未见查询条件与查询结果',
       SRC['zxgk'], '01.png', 'ocr', 'low', 'missing',
       '无失信记录声明', '截图不完整，无法证明"无记录"，须重新查询并截取结果页'),
    dp('军队采购失信名单（军队采购网）', '截图无可识别文字内容', SRC['plap'], '01.png/02.png',
       'ocr', 'low', 'missing', '军队采购类项目资格声明', '须重新查询并截取含企业名称与结果的页面'),
    dp('云梦泽智慧平台供应商资格', '供应商名称 北京兴业建达电气有限公司；状态"正常"；'
       '已准入产品 22 条（物料分类均为 A 类开头编码）', SRC['ymzec'], '02.png/03.png/04.png',
       'ocr', 'medium', 'to_verify', '中石油系统项目资格证明',
       '平台截图可作准入证明，但未显示有效期，建议补准入证书或平台截图完整版'),
]

# 资质
quals = [
    {'name': '安全生产标准化证书', 'level': '安全生产标准化三级企业',
     'cert_no': '京 III ??（待确认）', 'issuer': '房山区应急管理局',
     'valid': '待确认', 'source_file': q(1, '安全生产标准化证书'), 'evidence': 'ocr',
     'status': 'to_verify', 'note': '证书号与有效期 OCR 不清，须按原件补录'},
    {'name': '企业信用等级证书（AAA 系列，8 张）',
     'level': 'AAA 级诚信供应商 / AAA 级诚信经营示范单位 / 诚信企业家（谷会军）/ AAA 级 / '
              '电气行业 AAA 级诚信单位 / AAA 级质量服务诚信单位 / AAA 级重合同守信用企业 / AAA 级资信等级',
     'cert_no': 'XY5710432?690760（待确认）', 'issuer': '格兰德信用评价中心',
     'valid': '2024-12-02 至 2027-12-01', 'source_file': q(2, '企业信用等级AAA证书'),
     'evidence': 'ocr', 'status': 'to_verify',
     'note': '8 张证书为同一评价批次的不同称号；证书编号 OCR 不稳定，有效期个别页识别为 2027-12-01，建议以原件为准'},
    {'name': '海关报关单位注册登记证书', 'level': '—', 'cert_no': '待确认',
     'issuer': '中华人民共和国海关总署', 'valid': '长期（每年 6 月 30 日前提交年度报告）',
     'source_file': q(3, '中国人民共和国海关报关单位注册登记证书'), 'evidence': 'ocr',
     'status': 'to_verify', 'note': '证书正文（企业名称、海关注册编码）OCR 不清，须人工核对'},
    {'name': '北京市"专精特新"中小企业证书', 'level': '北京市"专精特新"中小企业',
     'cert_no': '待确认', 'issuer': '北京市经济和信息化局', 'valid': '2025-12 至 2028-12（有效期三年）',
     'source_file': q(4, '专精特新认证证书'), 'evidence': 'ocr', 'status': 'to_verify',
     'note': '另附北京股权交易中心"专精特新"专板（规范层）证书，公司代码 ZJTX?0469'},
    {'name': '高新技术企业证书', 'level': '高新技术企业', 'cert_no': 'GR202411003322',
     'issuer': '北京市（科委/财政局/税务局联合批准，OCR 不清）', 'valid': '2024-10-29 起三年',
     'source_file': q(11, '高新技术企业证书'), 'evidence': 'ocr', 'status': 'confirmed',
     'note': '05 号文件为同一证书的另一扫描件（证书编号 OCR 为 CR202411?3322），两文件重复'},
    {'name': '绿色低碳/碳中和信用评价证书（6 张）',
     'level': 'AAA（绿色低碳诚信承诺示范企业、绿色低碳诚信示范创建企业、碳中和诚信承诺示范企业、'
              '绿色低碳信用评价 AAA 级企业 ×3）',
     'cert_no': 'HXZC2026040103 / 0104 / 0105 / 0106 等', 'issuer': '华夏众诚（北京）国际信用评价有限公司',
     'valid': '2026-04-03 至 2029-04-02', 'source_file': q(6, '绿色发展规划方案中的低碳证书'),
     'evidence': 'ocr', 'status': 'confirmed', 'note': '同一文件另含"绿色工厂评价认证证书"与"绿色供应链管理体系认证证书（注册号 24G?124）"'},
    {'name': '商品售后服务认证证书', 'level': '五星级（GB/T 27922 商品售后服务评价体系）',
     'cert_no': 'HYJZ22?161S（待确认）', 'issuer': '北京寰宇九州认证有限公司',
     'valid': '待确认（初次发证 2022 年）', 'source_file': q(7, '售后服务认证证书'),
     'evidence': 'ocr', 'status': 'to_verify',
     'note': '与 12-服务认证证书疑为同一体系的旧版/新版，证书编号与有效期不同，须择一生效版本使用'},
    {'name': '质量管理体系认证证书', 'level': 'GB/T 19001-2016 / ISO 9001:2015',
     'cert_no': '21625Q?75?1S（待确认）', 'issuer': '北京寰宇九州认证有限公司',
     'valid': '2025 年 ? 月 ? 日 至 2028 年 ? 月 ? 日（待确认）',
     'source_file': q(8, '质量管理体系认证证书'), 'evidence': 'ocr', 'status': 'to_verify',
     'note': '覆盖范围：高压配电产品、网络机柜销售，高压成套开关设备等生产销售'},
    {'name': '职业健康安全管理体系认证证书', 'level': 'GB/T 45001-2020 / ISO 45001:2018',
     'cert_no': '21625S?75?1S（待确认）', 'issuer': '北京寰宇九州认证有限公司',
     'valid': '待确认', 'source_file': q(9, '职业健康安全管理体系认证证书'),
     'evidence': 'ocr', 'status': 'to_verify', 'note': '—'},
    {'name': '环境管理体系认证证书', 'level': 'GB/T 24001-2016 / ISO 14001:2015',
     'cert_no': '21625E975?1S（待确认）', 'issuer': '北京寰宇九州认证有限公司',
     'valid': '待确认（初次发证 20??-07）', 'source_file': q(10, '环境管理体系认证证书'),
     'evidence': 'ocr', 'status': 'to_verify', 'note': '证书载明住所为"北京市房山区德润南路 9 号院 3 号楼 3 层 398"，与营业执照住所不一致'},
    {'name': '服务认证证书', 'level': '五星级（GB/T 27922-2011）',
     'cert_no': 'HYJZ25FW1163R1S', 'issuer': '北京寰宇九州认证有限公司',
     'valid': '2025-07-29 至 2028-07-28（初次发证 2022-09-07）',
     'source_file': q(12, '服务认证证书'), 'evidence': 'ocr', 'status': 'confirmed',
     'note': '覆盖范围含箱式变电站、低压成套开关设备、母线槽、干式变压器等的售后服务'},
]

awards = [
    {'name': '北京市产品评价中心 产品质量创新贡献奖—创新成果奖（优秀奖）',
     'project': '2020 年神华集团撬装式箱变项目',
     'cert_no': 'BPEC-2020-644（登记证书编号：京科奖社证字第 11 号）',
     'issuer': '北京市产品评价中心（批准设奖机关：北京市科学技术委员会）',
     'date': '2020 年', 'people': '谷会军、赵雁双、杨虹蕾',
     'source_file': a(1, '企业创新成果奖证书'), 'evidence': 'ocr', 'status': 'confirmed',
     'note': '奖项名称 OCR 为"产品质量创新贡献奖—创新成果奖 优秀奖"'},
    {'name': '北京市用户满意企业', 'project': '—', 'cert_no': 'EC-2024-483',
     'issuer': '北京市用户满意认定实施机构（依据 T/BJEQ 002-2022 团体标准）',
     'date': '颁证 2024-11-08，有效期至 2026-11-07', 'people': '—',
     'source_file': a(2, '北京市用户满意企业'), 'evidence': 'ocr', 'status': 'confirmed',
     'note': '有效期已于 2026-11-07 届满（今日 2026-11-18），投标引用前须确认是否已复评'},
    {'name': '"创客中国"北京市中小企业创新创业大赛奖', 'project': '—', 'cert_no': '待确认',
     'issuer': '待确认', 'date': '待确认', 'people': '—',
     'source_file': a(3, '"创客中国"北京市中小企业创新创业大赛奖'), 'evidence': 'image_only',
     'status': 'missing', 'note': '该文件仅一张图片且 OCR 未识别出任何文字，奖项等级、年份、颁发单位均无法确认'},
]

ip_patents = []
KEYMAP = {'A_20260929': SRC['ip_all'], 'B_相关数据': SRC['ip_rel'], 'C_统计表格': SRC['ip_stat']}
for key, recs in ip['patents'].items():
    first = recs[0]
    dates = {r['file']: r['date'] for r in recs}
    distinct = set(d.strip() for d in dates.values())
    names = {r['name'].lstrip('-') for r in recs}
    ip_patents.append({
        'patent_no': key,
        'name': sorted(names, key=len)[0],
        'type': '发明专利' if '发明' in first['type'] else '实用新型',
        'date_raw': first['date'],
        'dates_by_source': dates,
        'date_conflict': len(distinct) > 1,
        'source_files': sorted(set(KEYMAP[k] for k in dates)),
    })
ip_patents.sort(key=lambda x: (x['type'], x['date_raw']))

# 已用证书原件 OCR 核实的授权公告日 / 申请日
VERIFIED = {
    '2021104270226': {'grant_date': '2022-09-06', 'apply_date': '2021-04-20',
                      'cert_no': '第5431070号', 'grant_pub_no': 'CN113433370B',
                      'inventors': '赵雁双、谷会军', 'patentee': '北京兴业建达电气有限公司；赵雁双；谷会军'},
    '2025117352010': {'grant_date': '2026-02-27', 'apply_date': '2025-11-25',
                      'cert_no': '第8735796号', 'grant_pub_no': 'CN121254058B',
                      'inventors': '谷会军、赵雁双', 'patentee': '北京兴业建达电气有限公司'},
    '2025216186165': {'grant_date': '2026-05-19', 'apply_date': '2025-07-31',
                      'cert_no': '第24242616号', 'grant_pub_no': 'CN224262065U',
                      'inventors': '谷会军、赵雁双', 'patentee': '北京兴业建达电气有限公司'},
    '201921859251X': {'grant_date': '2021-02-02', 'cert_no': '第12449379号'},
    '2020209172964': {'grant_date': '2021-02-05', 'cert_no': '第12467M6号'},
    '2022233033307': {'grant_date': '2023-05-12', 'apply_date': '2022-12-09'},
    '201921859251.X': {'grant_date': '2021-02-02', 'cert_no': '第12449379号'},
}
for p in ip_patents:
    v = VERIFIED.get(p['patent_no'])
    if v:
        p['verified'] = v
        p['date_note'] = '表格日期与证书不一致：证书载明授权公告日 %s%s' % (
            v['grant_date'], '，专利申请日 %s' % v['apply_date'] if v.get('apply_date') else '')
    else:
        p['date_note'] = '表格所列日期口径未统一，部分为申请日、部分为授权日，引用前须核对证书原件'

sw_name_map = {
    '15753494': ('一种智能操控的运行软件V1.0', '软著登字第15753494号', '2025SR1097296', '2025-06-26'),
    '1023167': ('兴业建达通信设备管理软件V1.0', '软著登字第1023167号', '2015SR136081', '2015-07-17'),
    '2931145': ('低压电路开关控制系统V1.0', '软著登字第2931145号', '2018SR602050', '2018-07-21'),
    '16794635': ('电力设备负荷智能预测与调控软件V1.0', '软著登字第16794635号', '2025SR2138437', '2025-11-04'),
}
ip_sw = []
seen_names = {}
for key, recs in ip['software'].items():
    first = recs[0]
    nm = first['name'].strip()
    meta = sw_name_map.get(key)
    if meta:
        nm_dedup, cert_no, reg_no, date = meta
        entry = {'name': nm_dedup, 'reg_no': reg_no, 'cert_no': cert_no, 'date': date}
    else:
        entry = {'name': nm, 'reg_no': first['reg_no'] or key, 'cert_no': '', 'date': first['date']}
    entry['issuer'] = '中华人民共和国国家版权局（中国版权保护中心审核）'
    entry['source_files'] = sorted(set(KEYMAP[r['file']] for r in recs))
    norm = nm.replace('V1.0', '').replace('V1．0', '').strip()
    if norm in seen_names:
        seen_names[norm].append(entry)
    else:
        seen_names[norm] = [entry]
        ip_sw.append(entry)
for norm, group in seen_names.items():
    if len(group) > 1:
        group[0]['has_alternate_id_record'] = True
        group[0]['note'] = ('同一软件在不同文件中分别以"证书号（软著登字第…号）"与"登记号（20xxSRxxxxxxx）"登记，'
                            '两条记录指向同一作品，已合并计 1 部')
        if not group[0]['cert_no']:
            group[0]['cert_no'] = group[1]['cert_no']

ip_sw.sort(key=lambda x: x['date'])

# ---------- 文件级清单 ----------
import hashlib, zipfile

ROOT = r'd:\HUAWEI ICT\biddocument_generator_agent\data_workspace\enterprise_credit_data'
meta_list = json.load(open(os.path.join(WORK, 'extract_meta.json'), encoding='utf-8'))

file_rows = []
img_sets = {}
doc_md5 = {}
for m in meta_list:
    p = os.path.join(ROOT, m['category'], m['file'])
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    doc_md5[(m['category'], m['file'])] = h.hexdigest()
    with zipfile.ZipFile(p) as z:
        hs = set(hashlib.md5(z.read(n)).hexdigest() for n in z.namelist() if n.startswith('word/media/'))
    img_sets[(m['category'], m['file'])] = hs
    file_rows.append({
        'category': m['category'], 'file': m['file'], 'size_mb': m['size_mb'],
        'text_chars': m['chars'], 'paragraphs': m['paragraphs'], 'tables': m['tables'],
        'images': m['media_count'], 'md5': h.hexdigest(),
    })

# 完全相同的文件
md5_groups = collections.defaultdict(list)
for (cat, fn), h in doc_md5.items():
    md5_groups[h].append(cat + '/' + fn)
dup_docs = {k: v for k, v in md5_groups.items() if len(v) > 1}

# 包含关系：A 的图片集合 ⊇ B
contained = {}
keys = list(img_sets)
for a in keys:
    for b in keys:
        if a == b or not img_sets[b]:
            continue
        if img_sets[b] <= img_sets[a] and len(img_sets[b]) < len(img_sets[a]):
            contained.setdefault(a, []).append(b)

for row in file_rows:
    k = (row['category'], row['file'])
    row['duplicate_of'] = [x for x in dup_docs.get(row['md5'], []) if x != row['category'] + '/' + row['file']]
    row['contains_all_images_of'] = sorted(x[0] + '/' + x[1] for x in contained.get(k, []))
    if row['file'] == '2-信用中国_2.docx':
        row['role'] = '重复副本（系统自动生成的副本，可删除）'
    elif row['duplicate_of']:
        row['role'] = '原文件（另有内容完全相同的副本）'
    elif row['contains_all_images_of']:
        row['role'] = '汇总件（完整收录下列分件）'
    else:
        parents = [x for x in keys if x != k and img_sets[k] and img_sets[k] <= img_sets[x]
                   and len(img_sets[x]) > len(img_sets[k])]
        if parents:
            row['role'] = '分件（内容已被 %s 完整收录）' % parents[0][1]
        else:
            row['role'] = '独立文件'

file_rows.sort(key=lambda r: (r['category'], r['file']))

extra_files = file_rows
extra_dups = {
    'identical_docx_pairs': [v for v in dup_docs.values()],
    'aggregate_files': [
        {'file': '4-企业资质与证书/企业资质与证书.docx',
         'covers': '01~12 号 12 份单证文件的全部证书图片（30 张，另 1 张为共用图）',
         'conclusion': '该汇总件可替代 12 份分件用于投标附件，但分件便于按证书类型单独检索'},
        {'file': '5-企业奖项与证书/企业奖项与证书.docx',
         'covers': '01~03 号 3 份奖项文件的全部图片（4 张）',
         'conclusion': '同上，汇总件可替代分件'},
        {'file': '3-企业知识产权/企业知识产权相关数据.docx',
         'covers': '发明专利证书（2 张）、实用新型专利证书（8 张）、软著证书（26 张），共 36 张',
         'conclusion': '为三份分件的合集，内容与分件完全重复'},
    ],
    'content_duplicates_within_file': [
        {'file': '3-企业知识产权/企业知识产权_20260929182715.docx',
         'issue': '实用新型表中第 26、27 行为同一专利（一种电气柜布线用铝合金线槽结构，专利号 2020209138484）',
         'conclusion': '统计数量时须按唯一专利号计，避免重复计数'},
        {'file': '4-企业资质与证书/05-高新技术企业证书.docx vs 11-高新技术企业证书.docx',
         'issue': '两份文件为同一张高新技术企业证书的不同扫描件，证书编号均为 GR202411003322',
         'conclusion': '保留 11 号（OCR 更清晰）即可'},
    ],
    'note': '2-信用中国_2.docx 与 2-信用中国.docx 二进制完全一致；该副本由系统自动生成（见 credit_file_links.json，linked_at 2026-09-24），可安全删除副本',
}

gaps = [
    {'category': '财务数据', 'missing': ['近三年审计报告/财务报表', '营业收入、净利润、资产负债率',
                                  '纳税证明', '银行资信证明/授信额度'],
     'impact': '资格审查与商务评分中的财务能力分无法填写，也无法证明注册资金实缴与经营规模',
     'priority': '高'},
    {'category': '业绩与项目案例', 'missing': ['同类项目合同（中标通知书、合同关键页）', '验收/用户证明',
                                      '业绩一览表可填的金额与时间'],
     'impact': '业绩分（通常 10-30 分）无法响应，是当前最大失分项；仅能从创新成果奖推测"2020 年神华集团撬装式箱变项目"一条线索',
     'priority': '高'},
    {'category': '人员与团队', 'missing': ['员工总数与社保缴纳人数', '项目经理/技术负责人简历与职称证书',
                                   '特种作业人员证书（电工进网作业等）'],
     'impact': '项目管理机构、人员配置表无法填写；技术评分中的人员素质分无法响应',
     'priority': '高'},
    {'category': '产品认证与检测', 'missing': ['3C 强制性产品认证证书', '型式试验报告/检测报告',
                                      '产品执行标准清单'],
     'impact': '技术响应表中"提供检测报告"类条款无法响应；箱变/开关柜类项目常为强制项',
     'priority': '高'},
    {'category': '施工与安装资质', 'missing': ['电力工程施工总承包资质', '承装（修、试）电力设施许可证',
                                      '安全生产许可证', '建筑机电安装工程专业承包资质'],
     'impact': '经营范围已含"建设工程施工/电气安装服务"，但无对应资质证书，涉及施工类标段将直接不合格',
     'priority': '高'},
    {'category': '信用查询时效', 'missing': ['投标截止日前 7/20 天内的信用中国报告',
                                     '国家企业信用信息公示系统最新报告', '裁判文书网/执行信息网查询结果页'],
     'impact': '现有报告为 2026-03 生成，已超时效，资格审查可能被判无效',
     'priority': '高'},
    {'category': '奖项补充', 'missing': ['"创客中国"奖项的等级、年份、颁发单位', '北京市用户满意企业复评情况'],
     'impact': '荣誉分填报缺乏可引用信息',
     'priority': '中'},
]

inventory = {
    'meta': {
        'title': '企业基础信息数据资产清单',
        'entity': '北京兴业建达电气有限公司',
        'generated_at': '2026-11-18',
        'source_root': r'd:\HUAWEI ICT\biddocument_generator_agent\data_workspace\enterprise_credit_data',
        'purpose': '为自动生成投标文件提供"哪条数据填到哪个位置"的检索依据，并识别必需数据缺口',
        'method': 'docx 内 XML 文本抽取（标准库）+ 内嵌图片导出 + Windows 内置 OCR（zh-Hans-CN）识读',
        'file_count': 30,
        'image_count': 236,
        'confidence_legend': {
            'high': '原文文字层直接可见，或 ≥2 份文件互相印证',
            'medium': 'OCR 识别清晰但仅单一来源',
            'low': 'OCR 识别模糊或截图缺失关键区域',
        },
        'status_legend': {
            'confirmed': '可直接用于标书填报',
            'to_verify': '需人工按原件核对后使用',
            'missing': '文件中不存在或无法识别',
        },
    },
    'summary': {
        '专利': {'发明专利': 2, '实用新型': 43, '唯一合计': 45},
        '软件著作权': {'唯一作品数': len(ip_sw), '说明': '按软件名称去重；按登记号计为 18 条，其中 2 条与证书号记录指向同一作品'},
        '资质认证': {'项目数': 11, '证书图片数': 30, '说明': '含 1 项重复的高新技术企业证书文件'},
        '奖项荣誉': {'项目数': 3, '证书图片数': 4},
        '信用平台': {'平台数': 6, '可用结论': 2, '待补查': 4},
    },
    'categories': [
        {'id': 'A', 'name': '企业基础身份信息', 'status': '充分',
         'completeness': '营业执照照面要素齐全，可支撑资格审查表、投标函、声明函的填写',
         'data_points': profile},
        {'id': 'B', 'name': '信用与合规记录', 'status': '单薄',
         'completeness': '6 个平台截图均存在，但查询时效普遍过期，2 个平台截图缺结果页',
         'data_points': credit},
        {'id': 'C', 'name': '知识产权', 'status': '充分',
         'completeness': '专利 45 项、软著 16 部，数量与明细可支撑技术分；但三份文件口径不一，日期列存在申请日/授权日混用',
         'patents': ip_patents, 'software': ip_sw},
        {'id': 'D', 'name': '资质与认证', 'status': '较充分',
         'completeness': '11 类资质均有证书图片，其中 5 类证书编号或有效期 OCR 不清需核对',
         'qualifications': quals},
        {'id': 'E', 'name': '奖项荣誉', 'status': '单薄',
         'completeness': '3 项奖项，1 项已过有效期，1 项仅有图片无法提取信息',
         'awards': awards},
        {'id': 'F', 'name': '缺失数据', 'status': '缺失', 'gaps': gaps},
    ],
}

inventory['files'] = extra_files
inventory['duplicates'] = extra_dups

with open(os.path.join(OUT, 'enterprise_data_inventory.json'), 'w', encoding='utf-8') as f:
    json.dump(inventory, f, ensure_ascii=False, indent=2)

print('patents', len(ip_patents), 'software', len(ip_sw), 'profile', len(profile),
      'credit', len(credit), 'quals', len(quals), 'awards', len(awards))
print('date conflicts:', sum(1 for p in ip_patents if p['date_conflict']))
