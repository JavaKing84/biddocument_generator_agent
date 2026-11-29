# 企业数据七步处理法

> 事实前提：企业交来的 .docx 绝大多数是「扫描件/截图 + 一行标题」，正文文字层不含事实数据；证书编号、发证机构、有效期只存在于内嵌图片里。**只做文本抽取必然拿不到数据。**

## S1 判文字层

```bash
python scripts/parse_docx.py 企业文件.docx --out work/text
```

看 `meta.json`：

| `text_layer` | 含义 | 下一步 |
| --- | --- | --- |
| `sufficient` | >800 字且有结构 | 可直接抽字段 |
| `thin` | 1~800 字，多为标题 | 文字层只作骨架，事实靠 OCR |
| `none` | 0 字 | 纯扫描件，必须 OCR |

同时看 `chars` 与 `table_count`：表格类文件（知识产权清单）文字层通常够用，证书类文件几乎全靠图。

## S2 导出内嵌图片

`parse_docx.py` 默认把 `word/media/*` 导出到 `work/media/`。按 `document.xml` 中图片的引用顺序保留文件名（`image1.png`…），保证"图片 ↔ 证书"的对应关系不丢。

## S3 本机中文 OCR

```powershell
powershell -ExecutionPolicy Bypass -File scripts/ocr_images.ps1 -Dir work\media -OutFile work\ocr\ocr.txt
```

- 引擎：`Windows.Media.Ocr`，优先 `zh-Hans-CN`，失败回落用户语言。
- 脚本会把宽度 >2600px 的图缩放后识别；**小尺寸网页截图的密集数字仍会错**（6 位代码、18 位编号）。
- OCR 结果按 `===== 图片名 [宽x高] =====` 分组，便于回指。
- 识别为空的图 + 文件 → 这是"不可读"的强信号，不要靠猜补齐。

## S4 逐条记账（六项元数据，缺一不可）

| 字段 | 取值 | 说明 |
| --- | --- | --- |
| `source_file` | 相对路径 | 如 `2-企业信用数据/1-国家企业信用信息公示系统.docx` |
| `source_location` | 段落号 / 表格行号 / 图片名 | 如 `image3.png`、`§4 表格第 2 行` |
| `evidence_type` | `text` / `ocr` / `filename_inferred` | 文件名推断只能用于线索，不能当事实 |
| `confidence` | `high` / `medium` / `low` | high=文字层或 ≥2 源互证；medium=单一源 OCR 清晰；low=OCR 模糊/截图缺关键区 |
| `status` | `confirmed` / `to_verify` / `missing` / `unreadable` | 只有 confirmed 可直接进标书 |
| `bid_usage` | 章节/字段 | 如 `七(一)基本情况表-注册资金` |

**铁律**：读不到就写 `to_verify` 或 `missing`，绝不补全、绝不"按常规填"。

## S5 按 A–F 六类归档

| 类 | 内容 | 典型来源 |
| --- | --- | --- |
| A 企业基础身份 | 名称、信用代码、法人、注册资本、成立日期、住所、类型、登记状态 | 信用信息公示系统报告截图 |
| B 信用与合规 | 信用中国、裁判文书、执行信息、行政处罚、平台准入 | 各查询平台截图 |
| C 知识产权 | 专利（按专利号去重）、软著（按登记号/证书号判重） | 知识产权清单表 + 证书图 |
| D 资质与认证 | 体系、AAA、高新、专精特新、安全生产、海关、服务认证 | 各证书图 |
| E 奖项荣誉 | 奖项名称、级别、年份、颁发单位 | 证书图 |
| F 缺失 | 财务、业绩、人员、产品认证与检测、施工资质 | ——（不存在，列缺口） |

## S6 冲突与重复（必须报，不许自行裁定）

1. **文件级重复**：MD5 相同 → 报"副本"；汇总件完整包含分件 → 报"汇总/分件关系"。
2. **数据级冲突**：同一事实多版本（专利授权日 vs 申请日、注册地址两版、软著两套编号、证书新旧两版）。
3. **数量口径**：按行数、按编号、按名称去重会得到不同数字，必须说明采用的去重键。
4. 处理方式：在清单中单列"冲突表"，给"各版本值 + 来源 + 建议以哪份为准 + 待操作者裁定"，**不要静默选一个**。

## S7 输出 JSON + Markdown 双清单

```json
{
  "meta": {"entity": "", "generated_at": "", "source_root": "", "file_count": 0, "image_count": 0,
            "status_legend": {"confirmed": "", "to_verify": "", "missing": "", "unreadable": ""}},
  "summary": {"专利": {}, "软件著作权": {}, "资质认证": {}, "奖项荣誉": {}, "信用平台": {}},
  "categories": [
    {"id": "A", "name": "企业基础身份信息", "status": "", "completeness": "",
     "data_points": [{"field": "", "value": "", "source_file": "", "source_location": "",
                       "evidence_type": "", "confidence": "", "status": "", "bid_usage": ""}]},
    {"id": "C", "patents": [], "software": []},
    {"id": "D", "qualifications": []},
    {"id": "E", "awards": []},
    {"id": "F", "gaps": []}
  ],
  "files": [], "duplicates": []
}
```

Markdown 清单固定 11 节：结论摘要 / 充分度总览 / A–F 逐类 / 缺失清单 / 重复与冲突 / 文件级清单 / 方法与可追溯性。

## 质量门

1. 每份 docx 都有 `text_layer` 判定记录，`thin/none` 的必须做过 OCR。
2. 每个数据点六项元数据齐全，`bid_usage` 能指到具体章节。
3. `confirmed` 的比例可解释（文字层/多源互证），不虚高。
4. 冲突表非空时必须写明"待裁定"，不得已在清单里选边。
5. 不可读清单写明：哪份文件、哪张图、什么现象、需操作者重传什么。
6. 双清单的统计数字必须一致（JSON 的 summary 与 MD 的总览）。
