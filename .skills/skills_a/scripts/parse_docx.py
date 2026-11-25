# -*- coding: utf-8 -*-
"""通用 docx 结构解析：文字层判定 / 块序抽取 / 表格网格 / 节属性 / 关键词命中 / 图片导出。

仅用标准库（zipfile + XML），不依赖 python-docx，适合在任意机器上跑。

用法：
  python parse_docx.py 招标文件.docx --out ./work
  python parse_docx.py 招标文件.docx --out ./work --keywords "评标,评分,技术规格,开标,密封"
  python parse_docx.py 招标文件.docx --out ./work --no-images

产物（--out 目录下）：
  blocks.txt    每个非空文本块一行，格式 `000| 文本`
  blocks.json   同上，JSON 数组
  media/        内嵌图片（默认导出）
  meta.json     文字层判定、块数、表格数、节属性、关键词命中、图片清单

判读规则（文字层）：
  sufficient : 非空文本 > 800 字，且表格/段落结构可读 → 直接解析，无需 OCR
  thin       : 1~800 字，多为标题 → 需导出图片走 OCR，文字层仅作骨架
  none       : 0 字 → 纯扫描件，必须 OCR
"""
import argparse
import hashlib
import json
import os
import re
import zipfile
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
DEFAULT_KEYWORDS = [
    '投标人须知', '评标', '评分', '得分', '资格', '资质', '业绩', '财务',
    '保证金', '技术规格', '参数', 'kVA', 'kV', '截止', '开标', '份数',
    '密封', '装订', '联合体', '交货', '质保', '标段', '最高限价', '否决', '废标',
]


def para_text(p):
    return ''.join(t.text or '' for t in p.iter(W + 't'))


def cell_text(tc):
    return ' '.join(para_text(p) for p in tc.findall(W + 'p')).strip()


def tbl_rows(tbl):
    rows = []
    for tr in tbl.findall(W + 'tr'):
        rows.append([cell_text(tc) for tc in tr.findall(W + 'tc')])
    return rows


def walk(container, out, tables):
    for b in list(container):
        tag = b.tag.replace(W, '')
        if tag == 'p':
            t = para_text(b)
            if t.strip():
                out.append(t)
        elif tag == 'tbl':
            rows = tbl_rows(b)
            tables.append(rows)
            out.append('[TABLE] ' + ' / '.join('|'.join(r) for r in rows))
        elif tag in ('sdt', 'sdtContent'):
            walk(b, out, tables)


def sections(root):
    res = []
    for s in root.iter(W + 'sectPr'):
        pg, mar = s.find(W + 'pgSz'), s.find(W + 'pgMar')

        def g(e, attr):
            return int(e.get(W + attr)) if (e is not None and e.get(W + attr)) else None

        w, h = g(pg, 'w'), g(pg, 'h')
        res.append({
            'page_w_twips': w, 'page_h_twips': h,
            'page_cm': [round(w / 567, 2) if w else None, round(h / 567, 2) if h else None],
            'orientation': (pg.get(W + 'orient') if pg is not None else None) or 'portrait',
            'margin_twips': {'top': g(mar, 'top'), 'bottom': g(mar, 'bottom'),
                             'left': g(mar, 'left'), 'right': g(mar, 'right')},
            'margin_cm': {k: (round(v / 567, 2) if v else None)
                          for k, v in {'top': g(mar, 'top'), 'bottom': g(mar, 'bottom'),
                                       'left': g(mar, 'left'), 'right': g(mar, 'right')}.items()},
        })
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('docx')
    ap.add_argument('--out', default='./work')
    ap.add_argument('--keywords', default=','.join(DEFAULT_KEYWORDS))
    ap.add_argument('--no-images', action='store_true')
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    z = zipfile.ZipFile(args.docx)
    names = z.namelist()
    root = ET.fromstring(z.read('word/document.xml'))
    body = root.find(W + 'body')

    blocks, tables = [], []
    walk(body, blocks, tables)

    chars = sum(len(b) for b in blocks)
    if chars == 0:
        layer = 'none'
    elif chars < 800:
        layer = 'thin'
    else:
        layer = 'sufficient'

    kws = [k.strip() for k in args.keywords.split(',') if k.strip()]
    hits = {}
    for k in kws:
        idx = [i for i, b in enumerate(blocks) if k in b]
        hits[k] = {'count': len(idx), 'blocks': idx[:12]}

    media = [n for n in names if n.startswith('word/media/')]
    if not args.no_images:
        imgdir = os.path.join(args.out, 'media')
        os.makedirs(imgdir, exist_ok=True)
        for n in media:
            with open(os.path.join(imgdir, os.path.basename(n)), 'wb') as f:
                f.write(z.read(n))

    sha = hashlib.sha256(open(args.docx, 'rb').read()).hexdigest()
    meta = {
        'source': os.path.abspath(args.docx),
        'sha256': sha,
        'bytes': os.path.getsize(args.docx),
        'text_layer': layer,
        'chars': chars,
        'block_count': len(blocks),
        'table_count': len(tables),
        'image_count': len(media),
        'images': media,
        'sections': sections(root),
        'keyword_hits': hits,
        'headers_footers': [n for n in names if re.search(r'(header|footer)\d*\.xml$', n)],
    }

    with open(os.path.join(args.out, 'blocks.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join('%03d| %s' % (i, b) for i, b in enumerate(blocks)))
    with open(os.path.join(args.out, 'blocks.json'), 'w', encoding='utf-8') as f:
        json.dump(blocks, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)

    print('text_layer=%s chars=%d blocks=%d tables=%d images=%d' % (
        layer, chars, len(blocks), len(tables), len(media)))
    print('->', os.path.abspath(args.out))
    if layer != 'sufficient':
        print('!! 文字层不足，必须导出图片走 OCR（见 scripts/ocr_images.ps1）')


if __name__ == '__main__':
    main()
