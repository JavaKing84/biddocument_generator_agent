# -*- coding: utf-8 -*-
"""工作空间契约自检：目录分工、文档编号、询问归档、失效路径与断链。

用法：
  python check_workspace.py --workspace "D:/HUAWEI ICT/biddocument_generator_agent/data_workspace"

退出码：0 = 通过（可有 warn）；1 = 存在 FAIL（契约被破坏，先修再生成）。
"""
import argparse
import glob
import os
import re
import sys

REQUIRED = [
    ('enterprise_credit_data', 'dir', '企业基础信息（只读）'),
    ('project_bidding_data', 'dir', '招标输入（只读）'),
    ('project_bidding_data/询问', 'dir', '操作者指令归档'),
    ('project_work_data/回复A', 'dir', '唯一产出位置'),
    ('project_work_data/回复A/work', 'dir', '中间件'),
]
DOCS = ['00-招标书详细目录.md', '01-招标文件解析.md', '02-数据缺口对照表.md', '03-对话记录.md']
STALE_PATTERNS = [
    (r'2026-\d{2}-\d{2}[\\/]enterprise-data-inventory', '企业清单旧位置'),
    (r'project_work_data[\\/](?!回复A)[^\s`|)]+', '产出旧项目子目录'),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workspace', default='./data_workspace')
    args = ap.parse_args()
    ws = os.path.abspath(args.workspace)
    fails, warns = [], []

    if not os.path.isdir(ws):
        print('FAIL 工作空间不存在: %s' % ws)
        return 1

    for rel, kind, desc in REQUIRED:
        if not os.path.exists(os.path.join(ws, rel)):
            fails.append('缺少 %s（%s）' % (rel, desc))

    reply = os.path.join(ws, 'project_work_data', '回复A')
    for d in DOCS:
        if os.path.isdir(reply) and not os.path.exists(os.path.join(reply, d)):
            warns.append('产出缺 %s' % d)

    # 旧项目子目录残留
    pwd = os.path.join(ws, 'project_work_data')
    if os.path.isdir(pwd):
        for n in os.listdir(pwd):
            p = os.path.join(pwd, n)
            if os.path.isdir(p) and n != '回复A':
                warns.append('存在旧产出目录：project_work_data/%s（应迁到 回复A 并删除）' % n)

    # 询问编号连续性
    ask = os.path.join(ws, 'project_bidding_data', '询问')
    if os.path.isdir(ask):
        nums = sorted(int(m.group(1)) for f in os.listdir(ask)
                      if (m := re.match(r'(\d+)-.*\.md$', f)))
        if nums and nums != list(range(1, len(nums) + 1)):
            warns.append('询问编号不连续：%s' % nums)

    # 文档内失效路径与断链
    for f in glob.glob(os.path.join(reply, '*.md')):
        txt = open(f, encoding='utf-8', errors='ignore').read()
        for pat, why in STALE_PATTERNS:
            for m in re.finditer(pat, txt):
                warns.append('%s 含%s：%s' % (os.path.basename(f), why, m.group(0)[:60]))
        for m in re.finditer(r'file:///([^\s)\]"]+)', txt):
            p = m.group(1).replace('%20', ' ')
            if not os.path.exists(p):
                warns.append('%s 断链：%s' % (os.path.basename(f), p[-70:]))

    for w in dict.fromkeys(warns):
        print('WARN', w)
    for e in fails:
        print('FAIL', e)
    print('\n结果：%d FAIL / %d WARN' % (len(fails), len(set(warns))))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
