# -*- coding: utf-8 -*-
"""解析知识产权三份文档的表格，计算唯一/重复统计。"""
import os, re, json, collections

TEXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'text')


def parse_tables(path):
    out, cur, name = [], None, None
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            m = re.match(r'^\[TABLE (\d+)\]$', line)
            if m:
                cur = []
                out.append({'idx': int(m.group(1)), 'rows': cur})
                continue
            if line == '[/TABLE]':
                cur = None
                continue
            if cur is not None and line.strip():
                cur.append([c.strip() for c in line.split('|')])
    return out


def norm_patent(s):
    s = s.replace('专利号', '').replace('专利 号', '').replace('ZL', '').replace('zl', '')
    s = re.sub(r'[^0-9Xx]', '', s)
    return s.upper()


def norm_sw(s):
    return re.sub(r'[^0-9A-Za-z]', '', s).upper()


files = {
    'A_20260929': '3-企业知识产权__企业知识产权_20260929182715.txt',
    'B_相关数据': '3-企业知识产权__企业知识产权相关数据.txt',
    'C_统计表格': '3-企业知识产权__知识产权数据统计表格.txt',
}

pat = collections.defaultdict(list)   # key -> [(file, name, date, type)]
sw = collections.defaultdict(list)

for tag, fn in files.items():
    tables = parse_tables(os.path.join(TEXT, fn))
    for t in tables:
        rows = t['rows']
        if not rows:
            continue
        header = rows[0]
        joined = '|'.join(header)
        if '专利名称' in joined:
            for r in rows[1:]:
                if len(r) < 4:
                    continue
                if '专利名称' in r[0]:
                    continue
                name, date, no = r[1], r[2], r[3]
                ptype = r[4] if len(r) > 4 else ''
                k = norm_patent(no)
                if not k:
                    continue
                pat[k].append({'file': tag, 'seq': r[0], 'name': name, 'date': date,
                               'no': no, 'type': ptype})
        elif '软件名称' in joined:
            for r in rows[1:]:
                if len(r) < 6:
                    continue
                no = r[3] if len(r) > 3 else ''
                k = norm_sw(r[3])
                sw[k].append({'file': tag, 'seq': r[0], 'name': r[4], 'date': r[5],
                              'cert_no': r[3], 'reg_no': '', 'issuer': r[2]})
        elif len(rows[0]) >= 6 and rows[0][0].isdigit():
            # 无表头的软著表（B/C 文件）：序号|类型|发证机构|登记号|软件名称|日期
            for r in rows:
                if len(r) < 6:
                    continue
                k = norm_sw(r[3])
                sw[k].append({'file': tag, 'seq': r[0], 'name': r[4], 'date': r[5],
                              'cert_no': '', 'reg_no': r[3], 'issuer': r[2]})

print('=== 专利 ===')
print('唯一专利数(按专利号):', len(pat))
type_count = collections.Counter()
for k, v in pat.items():
    t = v[-1]['type']
    type_count[t] += 1
print('按类型:', dict(type_count))
print('跨文件重复的专利:', sum(1 for v in pat.values() if len(set(x['file'] for x in v)) > 1))
for k, v in pat.items():
    if len(v) > 1:
        print(' ', k, [(x['file'], x['seq'], x['date']) for x in v])
print()
print('=== 软著 ===')
print('唯一软著数:', len(sw))
for k, v in sw.items():
    if len(v) > 1:
        print(' ', k, [(x['file'], x['seq'], x['name'][:22]) for x in v])
print()
print('--- A 文件独有 ---')
for k, v in pat.items():
    if set(x['file'] for x in v) == {'A_20260929'}:
        print(' PAT', k, v[0]['name'], v[0]['date'])
for k, v in sw.items():
    if set(x['file'] for x in v) == {'A_20260929'}:
        print(' SW ', k, v[0]['name'], v[0]['date'])
print()
print('--- B 文件独有 ---')
for k, v in pat.items():
    if set(x['file'] for x in v) == {'B_相关数据'}:
        print(' PAT', k, v[0]['name'], v[0]['date'])
for k, v in sw.items():
    if set(x['file'] for x in v) == {'B_相关数据'}:
        print(' SW ', k, v[0]['name'], v[0]['date'])

json.dump({'patents': pat, 'software': sw}, open('ip_parsed.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
