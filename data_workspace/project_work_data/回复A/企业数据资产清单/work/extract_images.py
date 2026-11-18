# -*- coding: utf-8 -*-
"""从 docx 中导出 word/media 图片，并按文档内出现顺序命名。"""
import os, sys, zipfile, re
import xml.etree.ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

ROOT = r'd:\HUAWEI ICT\biddocument_generator_agent\data_workspace\enterprise_credit_data'
WORK = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(WORK, 'media')
os.makedirs(OUT, exist_ok=True)


def safe(s):
    return re.sub(r'[\\/:*?"<>|]', '_', s)


def extract_media(path, dest):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        doc = z.read('word/document.xml')
        rels = z.read('word/_rels/document.xml.rels').decode('utf-8', 'ignore')
        rel_map = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
        order = []
        for rid in re.findall(r'r:embed="([^"]+)"', doc.decode('utf-8', 'ignore')):
            t = rel_map.get(rid)
            if t:
                order.append('word/' + t.replace('../', ''))
        seen, seq = set(), []
        for n in order:
            if n not in seen and n in names:
                seen.add(n)
                seq.append(n)
        for n in sorted(names):
            if n.startswith('word/media/') and n not in seen:
                seq.append(n)
        result = []
        for idx, n in enumerate(seq, 1):
            ext = os.path.splitext(n)[1].lower()
            out = os.path.join(dest, '%02d%s' % (idx, ext))
            with open(out, 'wb') as f:
                f.write(z.read(n))
            result.append({'seq': idx, 'path': out, 'src': n,
                           'size_kb': round(os.path.getsize(out) / 1024, 1)})
        return result


if __name__ == '__main__':
    allout = []
    for cat in sorted(os.listdir(ROOT)):
        cdir = os.path.join(ROOT, cat)
        if not os.path.isdir(cdir):
            continue
        for fn in sorted(os.listdir(cdir)):
            if not fn.lower().endswith('.docx') or fn.startswith('~$'):
                continue
            d = os.path.join(OUT, safe(cat + '__' + os.path.splitext(fn)[0]))
            os.makedirs(d, exist_ok=True)
            try:
                res = extract_media(os.path.join(cdir, fn), d)
                print('%s -> %d images' % (fn, len(res)))
            except Exception as e:
                print('ERR %s: %r' % (fn, e))
