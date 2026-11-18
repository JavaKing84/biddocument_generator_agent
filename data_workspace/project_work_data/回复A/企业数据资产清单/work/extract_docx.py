# -*- coding: utf-8 -*-
"""基于标准库的 docx 文本/表格提取器（不依赖 python-docx）。
用法: py extract_docx.py <docx路径> [--out 输出txt]
"""
import sys, os, zipfile, re
import xml.etree.ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def para_text(p):
    parts = []
    for node in p.iter():
        tag = node.tag
        if tag == W + 't':
            parts.append(node.text or '')
        elif tag == W + 'tab':
            parts.append('\t')
        elif tag == W + 'br':
            parts.append('\n')
    return ''.join(parts).strip()


def cell_text(tc):
    return ' '.join(para_text(p) for p in tc.findall(W + 'p')).strip()


def extract(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        xml = z.read('word/document.xml')
        core = None
        if 'docProps/core.xml' in names:
            core = z.read('docProps/core.xml').decode('utf-8', 'ignore')
        media = [n for n in names if n.startswith('word/media/')]
        media_bytes = sum(z.getinfo(n).file_size for n in media)
    root = ET.fromstring(xml)
    body = root.find(W + 'body')
    lines = []
    n_tables = 0
    for child in body:
        if child.tag == W + 'p':
            t = para_text(child)
            if t:
                lines.append(t)
        elif child.tag == W + 'tbl':
            n_tables += 1
            lines.append('[TABLE %d]' % n_tables)
            for tr in child.findall(W + 'tr'):
                cells = [cell_text(tc) for tc in tr.findall(W + 'tc')]
                if any(cells):
                    lines.append(' | '.join(cells))
            lines.append('[/TABLE]')
    meta = {
        'file': os.path.basename(path),
        'size_mb': round(os.path.getsize(path) / 1048576, 2),
        'paragraphs': sum(1 for c in body if c.tag == W + 'p'),
        'tables': n_tables,
        'media_count': len(media),
        'media_mb': round(media_bytes / 1048576, 2),
        'core_xml': core,
    }
    return meta, '\n'.join(lines)


if __name__ == '__main__':
    path = sys.argv[1]
    meta, text = extract(path)
    print('== META ==', file=sys.stderr)
    for k, v in meta.items():
        if k != 'core_xml':
            print('%s: %s' % (k, v), file=sys.stderr)
    if '--out' in sys.argv:
        out = sys.argv[sys.argv.index('--out') + 1]
        with open(out, 'w', encoding='utf-8') as f:
            f.write(text)
        print('written %s (%d chars)' % (out, len(text)), file=sys.stderr)
    else:
        print(text)
