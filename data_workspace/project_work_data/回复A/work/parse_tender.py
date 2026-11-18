# -*- coding: utf-8 -*-
"""解析招标/响应文件 docx：判断文字层、统计结构、抽取图片、关键词定位。"""
import zipfile, re, os, json, hashlib, sys
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
SRC = r'd:\HUAWEI ICT\biddocument_generator_agent\data_workspace\project_bidding_data\中国石油云南销售分公司箱式变压器框架招标响应说明文件.docx'
OUT = r'd:\HUAWEI ICT\biddocument_generator_agent\data_workspace\project_work_data\中国石油云南销售分公司箱式变压器框架招标\work'
os.makedirs(OUT, exist_ok=True)

z = zipfile.ZipFile(SRC)
names = z.namelist()
print('== parts ==')
for n in names:
    print(n, z.getinfo(n).file_size)
print('sha256:', hashlib.sha256(open(SRC, 'rb').read()).hexdigest())

doc = z.read('word/document.xml')
root = ET.fromstring(doc)

body = root.find(W + 'body')
blocks = list(body)
print('\n== body blocks ==', len(blocks))

def para_text(p):
    return ''.join(t.text or '' for t in p.iter(W + 't'))

# 逐块文本 + 段落属性
texts = []
for i, b in enumerate(blocks):
    tag = b.tag.replace(W, '')
    if tag == 'p':
        t = para_text(b)
        if t.strip():
            texts.append(t)
    elif tag == 'tbl':
        rows = []
        for tr in b.findall(W + 'tr'):
            cells = []
            for tc in tr.findall(W + 'tc'):
                cells.append(' '.join(para_text(p) for p in tc.findall(W + 'p')).strip())
            rows.append(cells)
        texts.append('[TABLE] ' + ' / '.join('|'.join(r) for r in rows))

print('non-empty text blocks:', len(texts), 'chars:', sum(len(t) for t in texts))

# 关键词检索
kws = ['投标人须知', '评标', '评分', '得分', '资格', '资质', '业绩', '财务', '保证金',
       '技术规格', '参数', 'kVA', 'kV', '截止', '开标', '份数', '密封', '装订', '联合体',
       '交货', '质保', '云南', '标段', '包号', '最高限价', '否决', '废标', '近三年']
print('\n== keyword hits ==')
for k in kws:
    hits = [(i, t[:80]) for i, t in enumerate(texts) if k in t]
    print(f'{k}: {len(hits)}')
    for h in hits[:6]:
        print('    #%d %s' % h)

# 节属性（纸张/页边距）
sect = root.iter(W + 'sectPr')
print('\n== sections ==')
for s in sect:
    pg = s.find(W + 'pgSz'); mar = s.find(W + 'pgMar')
    def g(e, attr):
        return e.get(W + attr) if e is not None else None
    print('pgSz w=%s h=%s orient=%s | margins t=%s b=%s l=%s r=%s' % (
        g(pg, 'w'), g(pg, 'h'), g(pg, 'orient'), g(mar, 'top'), g(mar, 'bottom'), g(mar, 'left'), g(mar, 'right')))

# 样式使用情况
styles = {}
for p in root.iter(W + 'p'):
    pPr = p.find(W + 'pPr')
    sid = None
    if pPr is not None:
        ps = pPr.find(W + 'pStyle')
        if ps is not None:
            sid = ps.get(W + 'val')
    styles[sid] = styles.get(sid, 0) + 1
print('\n== pStyle usage ==', styles)

# 页眉页脚是否存在
print('\n== headers/footers ==', [n for n in names if 'header' in n or 'footer' in n])

# 抽取图片
media = [n for n in names if n.startswith('word/media/')]
print('\n== media ==', media)
imgdir = os.path.join(OUT, 'media')
os.makedirs(imgdir, exist_ok=True)
for n in media:
    with open(os.path.join(imgdir, os.path.basename(n)), 'wb') as f:
        f.write(z.read(n))
    print('saved', os.path.basename(n), z.getinfo(n).file_size)

with open(os.path.join(OUT, 'blocks.json'), 'w', encoding='utf-8') as f:
    json.dump(texts, f, ensure_ascii=False, indent=1)

with open(os.path.join(OUT, 'blocks.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join('%03d| %s' % (i, t) for i, t in enumerate(texts)))
