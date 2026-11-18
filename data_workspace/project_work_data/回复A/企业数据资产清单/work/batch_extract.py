# -*- coding: utf-8 -*-
"""批量提取 enterprise_credit_data 下所有 docx 的文本，输出到 work/text/。"""
import os, json, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_docx import extract

ROOT = r'd:\HUAWEI ICT\biddocument_generator_agent\data_workspace\enterprise_credit_data'
WORK = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(WORK, 'text')
os.makedirs(OUT, exist_ok=True)

metas = []
for cat in sorted(os.listdir(ROOT)):
    cdir = os.path.join(ROOT, cat)
    if not os.path.isdir(cdir):
        continue
    for fn in sorted(os.listdir(cdir)):
        if not fn.lower().endswith('.docx') or fn.startswith('~$'):
            continue
        path = os.path.join(cdir, fn)
        rec = {'category': cat, 'file': fn}
        try:
            meta, text = extract(path)
            meta.pop('core_xml', None)
            rec.update(meta)
            rec['chars'] = len(text)
            safe = (cat + '__' + fn).replace('.docx', '') + '.txt'
            with open(os.path.join(OUT, safe), 'w', encoding='utf-8') as f:
                f.write(text)
            rec['text_file'] = safe
            rec['status'] = 'ok'
        except Exception as e:
            rec['status'] = 'error'
            rec['error'] = repr(e)
            traceback.print_exc()
        metas.append(rec)
        print(json.dumps(rec, ensure_ascii=False))

with open(os.path.join(WORK, 'extract_meta.json'), 'w', encoding='utf-8') as f:
    json.dump(metas, f, ensure_ascii=False, indent=2)
print('TOTAL', len(metas))
