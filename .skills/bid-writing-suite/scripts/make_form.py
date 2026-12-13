#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_form.py —— 缺失项与填写指引 HTML 表单生成器（填入回档模式）。

输入：标书写作要求模版.json（bid-tender-analyzer 产出，含 chapters[].fields[]）
输出：缺失项与填写指引.html（自包含，浏览器双击打开即填）

三部分结构：
  第一部分  缺失信息与填写区（★必填/○选填，一个信息一个格，标签＋格子）
  第二部分  功能介绍与填写方法（支持复制粘贴图片）
  第三部分  缺失信息出现位置（按模版章节顺序列举）

填写体验：
  - placeholder 灰提示，输入即消失（原生行为）
  - 红色★标必填、灰色○标选填
  - 标准化校验：身份证18位/统一社会信用代码18位/手机11位/邮箱/金额，错则红框＋红字报错
  - 点“保存”→ 校验 → 导出 已填数据.json → 告诉 AI“已填写完成”→ AI 回填

隐私：本表单生成的 JSON 仅用于本次回填，回填后由生成流程删除（不落盘、不记日志）。

用法：
  python make_form.py --template 标书写作要求模版.json --out 缺失项与填写指引.html
"""
from __future__ import annotations

import argparse
import json
import re
from collections import OrderedDict
from pathlib import Path

# 资信目录 -> 分组名
GROUP_MAP = {
    "1-企业证照基本信息": "企业基本信息",
    "9-供应商基本情况表": "企业联系与基本情况",
    "4-企业资质与证书": "企业资质",
    "6-企业经营业绩": "经营业绩",
    "7-财务与审计": "财务",
    "2-企业信用数据": "信用与诉讼",
    "10-产品技术特性参数表": "产品技术参数",
    "11-货物组件材料配置表": "产品配置",
    "12-产品检测检验报告": "检测报告",
    "20-静态模版文档": "服务与人员",
    "3-企业知识产权": "知识产权",
    "5-企业奖项与证书": "奖项与证书",
}


def infer_input(key: str, label: str) -> str:
    name = f"{key}{label}"
    if any(k in name for k in ["扫描件", "图片", "复印件", "截图", "照片", "证书", "报告", "发票", "许可证"]):
        return "image"
    if any(k in name for k in ["说明", "描述", "简介", "概况", "方案", "清单", "内容", "情况"]):
        return "textarea"
    return "text"


def infer_rules(key: str, label: str) -> list[str]:
    name = f"{key}{label}"
    rules = []
    if "身份证" in name:
        rules.append("idcard")
    if "信用代码" in name:
        rules.append("credit")
    if "手机" in name:
        rules.append("phone")
    if "邮箱" in name:
        rules.append("email")
    if any(k in name for k in ["金额", "报价", "价格", "营业额", "注册资本"]):
        rules.append("money")
    return rules


def group_name(source: str) -> str:
    if source.startswith("credit:"):
        d = source.split(":", 1)[1]
        return GROUP_MAP.get(d, d.split("-", 1)[-1] if "-" in d else d)
    if source == "manual":
        return "人工确认"
    return "投标决策值（报价/税率/交货期/日期等）"


def classify_verbatim_key(key: str):
    """verbatim 里的 {{槽位}} 没有 source，按名称推断。返回 (source, group) 或 None(跳过)。"""
    k = key
    if len(k.strip()) <= 1 or any(x in k for x in ["编号", "分标", "包号", "包名称", "分标名称", "分标编号", "保证金金额", "收款账户", "截止", "最高限价", "大写", "招标人名称", "项目名称", "质量承诺", "备注", "其他补充说明"]):
        return None  # 单字/招标文件给定/待确认/派生，不进填写区
    if any(x in k for x in ["身份证", "营业执照", "法人", "法定代表人", "开户", "银行账号", "注册资本", "注册地址", "成立时间", "资质", "业绩", "审计", "财务", "检测", "报告", "人员", "联系人", "地址", "电话", "邮箱", "网址", "邮编", "制造商", "发明", "专利", "软著"]):
        return ("credit:企业信息", "企业信息")
    return ("project_data", "投标决策值（报价/税率/交货期/日期等）")


def collect_slots(tpl: dict) -> dict:
    """收集用户需填的槽位（去重），含出现位置。优先取 fields[]，再从 verbatim 补 {{槽位}}。"""
    slots: OrderedDict[str, dict] = OrderedDict()
    for ch in tpl.get("chapters", []):
        ch_label = f"{ch.get('no', '')}　{ch.get('title', '')}".strip()
        for f in ch.get("fields", []):
            key = f.get("key", "")
            src = f.get("source", "")
            if not (src.startswith("credit:") or src in ("project_data", "manual")):
                continue
            if key not in slots:
                slots[key] = {"label": f.get("label") or key, "source": src,
                              "required": bool(f.get("required", False)), "locations": []}
            if ch_label and ch_label not in slots[key]["locations"]:
                slots[key]["locations"].append(ch_label)
        # 从 verbatim / sub_items 里补 {{槽位}}
        texts = [ch.get("verbatim", "")]
        for si in ch.get("sub_items", []):
            texts.append(si.get("verbatim", ""))
        for txt in texts:
            for m in re.finditer(r"\{\{\s*([^{}]+?)\s*\}\}", txt or ""):
                key = m.group(1).strip()
                if not key or key in slots:
                    continue
                res = classify_verbatim_key(key)
                if res is None:
                    continue
                src, grp = res
                slots[key] = {"label": key, "source": src, "required": True, "locations": [ch_label] if ch_label else []}
    # 补充常见投标决策值（即使模版没显式列）
    for k in ("投标报价", "税率", "交货期", "签署日期"):
        slots.setdefault(k, {"label": k, "source": "project_data", "required": True, "locations": ["投标函/报价表"]})
    return slots


def field_html(key: str, s: dict) -> str:
    itype = infer_input(key, s["label"])
    rules = infer_rules(key, s["label"])
    required = s["required"]
    star = "★" if required else "○"
    cls = "required" if required else "optional"
    data_req = "true" if required else "false"
    rules_json = json.dumps(rules, ensure_ascii=False)
    ph = f"请输入{s['label']}" if itype == "text" else ""
    if itype == "image":
        return (
            f'<div class="field {cls}" data-required="{data_req}">'
            f'<div class="label"><span class="star">{"★" if required else "○"}</span> {s["label"]}'
            f'{"　<span class=req-tag>必填</span>" if required else "　<span class=opt-tag>选填</span>"}</div>'
            f'<div class="img-box" data-key="{key}" data-required="{data_req}" tabindex="0" title="点击上传，或直接 Ctrl+V 粘贴图片">'
            f'<span class="img-hint">点击上传 / 直接粘贴图片</span></div>'
            f'<div class="err-msg"></div></div>'
        )
    if itype == "textarea":
        return (
            f'<div class="field {cls}" data-required="{data_req}">'
            f'<div class="label"><span class="star">{"★" if required else "○"}</span> {s["label"]}</div>'
            f'<textarea data-key="{key}" data-required="{data_req}" data-rules=\'{rules_json}\' placeholder="{ph}"></textarea>'
            f'<div class="err-msg"></div></div>'
        )
    return (
        f'<div class="field {cls}" data-required="{data_req}">'
        f'<div class="label"><span class="star">{"★" if required else "○"}</span> {s["label"]}</div>'
        f'<input type="text" data-key="{key}" data-required="{data_req}" data-rules=\'{rules_json}\' placeholder="{ph}">'
        f'<div class="err-msg"></div></div>'
    )


def build_html(tpl: dict, groups: OrderedDict, slots: dict) -> str:
    proj = tpl.get("project", {})
    name = proj.get("name", "（未命名项目）")
    purchaser = proj.get("purchaser", "—")
    category = proj.get("category", "—")
    total = len(slots)
    req = sum(1 for s in slots.values() if s["required"])
    opt = total - req

    parts: list[str] = []
    parts.append("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>缺失项与填写指引</title>
<style>
* { box-sizing: border-box; }
body { font-family: "Microsoft YaHei", "PingFang SC", sans-serif; max-width: 900px; margin: 0 auto; padding: 24px; color: #222; }
h1 { text-align: center; letter-spacing: 4px; font-size: 26px; margin-bottom: 4px; }
.sub { text-align: center; color: #888; margin-bottom: 16px; }
.meta { background: #f5f7fa; border-left: 4px solid #2f6fd6; padding: 12px 16px; border-radius: 4px; font-size: 14px; line-height: 1.8; }
.meta b { color: #2f6fd6; }
.note { color: #c00; font-size: 13px; margin-top: 6px; }
h2.part { border-bottom: 2px solid #2f6fd6; padding-bottom: 6px; margin-top: 32px; font-size: 20px; }
h3.sec { font-size: 16px; margin: 20px 0 10px; background: #eef3fb; padding: 6px 10px; border-radius: 3px; }
.field { margin: 8px 0; padding: 6px 0; border-bottom: 1px dashed #eee; }
.field .label { font-size: 14px; margin-bottom: 4px; }
.star { color: #e60012; font-weight: bold; }
.req-tag { color: #e60012; font-size: 12px; }
.opt-tag { color: #999; font-size: 12px; }
input[type=text], textarea { width: 100%; padding: 8px 10px; font-size: 14px; border: 1px solid #ccc; border-radius: 4px; }
input::placeholder, textarea::placeholder { color: #bbb; }
textarea { min-height: 64px; resize: vertical; }
.img-box { border: 2px dashed #bbb; border-radius: 6px; min-height: 90px; display: flex; align-items: center; justify-content: center; cursor: pointer; background: #fafafa; }
.img-box:hover { border-color: #2f6fd6; }
.img-box img { max-width: 260px; max-height: 160px; }
.img-hint { color: #999; font-size: 13px; }
.field.error input, .field.error textarea, .field.error .img-box { border-color: #e60012; background: #fff5f5; }
.err-msg { color: #e60012; font-size: 12px; min-height: 16px; }
table.loc { border-collapse: collapse; width: 100%; font-size: 13px; margin-top: 8px; }
table.loc th, table.loc td { border: 1px solid #ddd; padding: 6px 8px; text-align: left; }
table.loc th { background: #2f6fd6; color: #fff; }
table.loc tr:nth-child(even) { background: #f7f9fc; }
.rules { background: #fff8e6; border: 1px solid #f0d98c; border-radius: 6px; padding: 12px 16px; font-size: 14px; line-height: 1.9; }
.rules li { margin: 4px 0; }
.toolbar { position: sticky; top: 0; background: #fff; padding: 10px 0; border-bottom: 1px solid #eee; z-index: 9; display: flex; gap: 10px; align-items: center; }
button { padding: 9px 18px; border: none; border-radius: 5px; cursor: pointer; font-size: 14px; }
#btnSave { background: #2f6fd6; color: #fff; }
#btnReset { background: #eee; color: #333; }
#tip { color: #2f6fd6; font-size: 13px; }
#out { width: 100%; min-height: 120px; margin-top: 10px; font-family: monospace; font-size: 12px; display: none; }
</style>
</head>
<body>
""")

    parts.append('<div class="toolbar"><button id="btnSave" onclick="save()">💾 保存 / 导出已填数据</button>'
                 '<button id="btnReset" onclick="resetAll()">清空重填</button><span id="tip"></span></div>')

    # 标题 + meta
    parts.append(f"""<h1>缺失项与填写指引</h1>
<div class="sub">（填入回档模式）</div>
<div class="meta">
<b>项目名称：</b>{name}<br>
<b>招标人：</b>{purchaser}　<b>采购类别：</b>{category}<br>
<b>本指引仅供投标人内部使用，不属于投标文件，不得编入标书递交。</b>
</div>
""")

    # 第一部分：缺失信息与填写区
    parts.append('<h2 class="part">第一部分　缺失信息与填写区</h2>')
    parts.append(f'<div class="rules"><b>填写规则：</b>本部分共 <b>{total}</b> 个填写格——<b style="color:#e60012">必填 {req} 格（红★）</b>、选填 {opt} 格（灰○）。'
                 '每个信息只填一次，同一信息在标书多处使用时自动同步。文字格直接键入（灰提示输入时自动消失）；图片格点击上传或直接 Ctrl+V 粘贴。全部填完后点上方「保存」，再告诉 AI「已填写完成」，AI 将自动审核并回填。</div>')
    idx = 0
    for grp, items in groups.items():
        parts.append(f'<h3 class="sec">【{idx + 1}】{grp}</h3>')
        idx += 1
        for key, s in items:
            parts.append(field_html(key, s))

    # 第二部分：功能介绍与填写方法
    parts.append("""<h2 class="part">第二部分　功能介绍与填写方法</h2>
<div class="rules">
<ol>
<li><b>自动同步：</b>同一信息在标书多处出现时，只需填写一次，回档时 AI 会自动同步到所有位置，无需重复填写。</li>
<li><b>文字格：</b>直接键入；框内灰色提示在开始输入时自动消失。</li>
<li><b>图片格（扫描件/证书/截图等）：</b>点击方框选择图片，或直接复制图片后在方框内按 Ctrl+V 粘贴，即可插入。</li>
<li><b>标准化审核：</b>身份证号、统一社会信用代码、手机号、邮箱、金额等会自动校验，格式不对会<b style="color:#e60012">变红报错</b>，避免少填/错填。</li>
<li><b>保存与回填：</b>全部填完后点击「保存」，会生成一份 <code>已填数据.json</code>；随后告诉 AI「已填写完成」，AI 将据此自动回填并生成标书。</li>
<li><b>隐私与销毁：</b>您填写的企业信息、身份证、报价等仅用于本次回填，回填完成后即<b>销毁删除</b>，不长期留存。</li>
</ol>
</div>""")

    # 第三部分：缺失位置列举
    parts.append('<h2 class="part">第三部分　缺失信息出现位置</h2>')
    parts.append('<table class="loc"><tr><th style="width:40px">#</th><th style="width:220px">信息</th><th>出现位置</th></tr>')
    for i, (key, s) in enumerate(slots.items(), 1):
        locs = "、".join(s["locations"]) if s["locations"] else "（标书相关章节）"
        parts.append(f'<tr><td>{i}</td><td>{("★" if s["required"] else "○")} {s["label"]}</td><td>{locs}</td></tr>')
    parts.append('</table>')

    # 输出区
    parts.append('<textarea id="out" readonly placeholder="保存后 JSON 会显示在这里"></textarea>')

    # JS
    parts.append("""<script>
const RULES = {
  idcard: { re: /^\\d{17}[\\dXx]$/, msg: '身份证号应为18位' },
  credit: { re: /^[0-9A-Z]{18}$/, msg: '统一社会信用代码应为18位' },
  phone:  { re: /^1\\d{10}$/, msg: '手机号应为11位' },
  email:  { re: /^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/, msg: '邮箱格式不正确' },
  money:  { re: /^\\d+(\\.\\d+)?$/, msg: '应为数字（如 123456.78）' }
};
function validateOne(el) {
  const box = el.closest('.field');
  const msgEl = box.querySelector('.err-msg');
  const v = el.value.trim();
  let err = '';
  if (el.dataset.required === 'true' && !v) err = '此项必填，请填写';
  else if (v) {
    const rules = JSON.parse(el.dataset.rules || '[]');
    for (const r of rules) { if (!RULES[r].re.test(v)) { err = RULES[r].msg; break; } }
  }
  box.classList.toggle('error', !!err);
  msgEl.textContent = err;
  return !err;
}
document.querySelectorAll('input[data-key], textarea[data-key]').forEach(el => {
  el.addEventListener('blur', () => validateOne(el));
  el.addEventListener('input', () => { const b = el.closest('.field'); b.classList.remove('error'); b.querySelector('.err-msg').textContent=''; });
});
document.querySelectorAll('.img-box').forEach(box => {
  box.addEventListener('click', () => {
    const inp = document.createElement('input'); inp.type='file'; inp.accept='image/*';
    inp.onchange = e => { const f=e.target.files[0]; const r=new FileReader(); r.onload=ev=>{ box.innerHTML='<img src="'+ev.target.result+'">'; box.classList.remove('error'); }; r.readAsDataURL(f); };
    inp.click();
  });
  box.addEventListener('paste', e => {
    const items = e.clipboardData && e.clipboardData.items; if(!items) return;
    for (const it of items) if (it.type.startsWith('image/')) {
      const f=it.getAsFile(); const r=new FileReader();
      r.onload=ev=>{ box.innerHTML='<img src="'+ev.target.result+'">'; box.classList.remove('error'); };
      r.readAsDataURL(f); e.preventDefault(); break;
    }
  });
});
function save() {
  let ok = true; const data = {};
  document.querySelectorAll('input[data-key], textarea[data-key]').forEach(el => { if(!validateOne(el)) ok=false; else if(el.value.trim()) data[el.dataset.key]=el.value.trim(); });
  document.querySelectorAll('.img-box[data-key]').forEach(box => {
    const img = box.querySelector('img');
    if (box.dataset.required==='true' && !img) { box.classList.add('error'); ok=false; }
    else if (img) data[box.dataset.key] = img.src;
  });
  const tip = document.getElementById('tip');
  if (!ok) { tip.style.color='#e60012'; tip.textContent='⚠ 有必填项未填或格式错误（红框标出），请修正后再保存。'; return; }
  const json = JSON.stringify(data, null, 2);
  const out = document.getElementById('out'); out.style.display='block'; out.value = json;
  const blob = new Blob([json], {type:'application/json'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download='已填数据.json'; a.click();
  tip.style.color='#2f6fd6'; tip.textContent='✅ 已保存并导出「已填数据.json」。现在可以告诉 AI「已填写完成」，AI 将自动回填。';
}
function resetAll() { document.querySelectorAll('input[data-key],textarea[data-key]').forEach(el=>{el.value=''; const b=el.closest('.field'); b.classList.remove('error'); b.querySelector('.err-msg').textContent='';}); document.querySelectorAll('.img-box').forEach(b=>b.innerHTML='<span class="img-hint">点击上传 / 直接粘贴图片</span>'); document.getElementById('tip').textContent=''; document.getElementById('out').style.display='none'; }
</script>
</body>
</html>""")

    return "\n".join(parts)


def build_docx(tpl: dict, groups: OrderedDict, slots: dict, out_path: Path) -> None:
    """生成 Word 版缺失项填写指引（三部分 + 标签｜空格表格）。"""
    try:
        from docx import Document
    except ImportError:
        print("[warn] 缺少 python-docx，跳过 docx 生成")
        return
    proj = tpl.get("project", {})
    doc = Document()
    doc.add_heading("缺失项与填写指引", level=0)
    doc.add_paragraph("（填入回档模式）")
    doc.add_paragraph(f"项目名称：{proj.get('name', '')}")
    doc.add_paragraph(f"招标人：{proj.get('purchaser', '')}　采购类别：{proj.get('category', '')}")
    doc.add_paragraph("（本指引仅供投标人内部使用，不属于投标文件，不得编入标书递交）")

    doc.add_heading("第一部分　缺失信息与填写区", level=1)
    for grp, items in groups.items():
        doc.add_heading(grp, level=2)
        tbl = doc.add_table(rows=0, cols=2)
        tbl.style = "Table Grid"
        for key, s in items:
            cells = tbl.add_row().cells
            cells[0].text = ("★ " if s["required"] else "○ ") + s["label"]
            cells[1].text = ""

    doc.add_heading("第二部分　功能介绍与填写方法", level=1)
    for line in [
        "1. 同一信息在标书多处出现时只需填写一次，回档时自动同步到全部位置。",
        "2. 文字格直接键入；图片格（扫描件/证书/截图）直接复制粘贴图片。",
        "3. 身份证号、统一社会信用代码、手机号、邮箱、金额等需按标准格式填写，避免少填错填。",
        "4. 全部填完后保存，并告诉 AI「已填写完成」，AI 将自动审核并回填。",
        "5. 您填写的信息仅用于本次回填，回填完成后即销毁删除。",
    ]:
        doc.add_paragraph(line)

    doc.add_heading("第三部分　缺失信息出现位置", level=1)
    tbl = doc.add_table(rows=1, cols=3)
    tbl.style = "Table Grid"
    for i, h in enumerate(["#", "信息", "出现位置"]):
        tbl.rows[0].cells[i].text = h
    for i, (key, s) in enumerate(slots.items(), 1):
        cells = tbl.add_row().cells
        cells[0].text = str(i)
        cells[1].text = ("★ " if s["required"] else "○ ") + s["label"]
        cells[2].text = "、".join(s["locations"]) if s["locations"] else "（标书相关章节）"

    doc.save(str(out_path))
    print(f"Word 表单 -> {out_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="生成缺失项与填写指引 HTML 表单")
    ap.add_argument("--template", required=True, help="标书写作要求模版.json")
    ap.add_argument("--out", required=True, help="输出 .html 路径")
    ap.add_argument("--docx", help="同时生成 Word 版 .docx 路径（可选）")
    args = ap.parse_args()

    tpl = json.loads(Path(args.template).read_text(encoding="utf-8"))
    slots = collect_slots(tpl)
    groups: OrderedDict[str, list] = OrderedDict()
    for key, s in slots.items():
        groups.setdefault(group_name(s["source"]), []).append((key, s))

    html_text = build_html(tpl, groups, slots)
    out = Path(args.out)
    out.write_text(html_text, encoding="utf-8")
    req = sum(1 for s in slots.values() if s["required"])
    print(f"表单 -> {out}（{len(slots)} 格：必填 {req}、选填 {len(slots)-req}；{len(groups)} 组）")
    if args.docx:
        build_docx(tpl, groups, slots, Path(args.docx))


if __name__ == "__main__":
    main()
