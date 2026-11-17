# 产出规范（md + json 双文件）

两个文件描述同一份模版，必须一一对应。`md` 是给模型/人读的操作手册，`json` 是给程序读的索引。
改一处必须同步另一处；不确定时以 `md` 为准，`json` 跟随。

---

## 一、Markdown 文件规范

### front matter（YAML，必须可被解析）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `template_id` | string | 是 | 唯一标识，建议 `<招标人缩写>-<地区>-<类别>-<年>-<序号>`，如 `CNPC-YN-XFBD-2026-01` |
| `template_version` | string | 是 | 语义化版本，内容变更递增 |
| `generated_at` | string | 是 | `YYYY-MM-DD` |
| `source_file` | string | 是 | 源 docx 文件名（不改名） |
| `source_sha256` | string | 是 | 64 位小写十六进制 |
| `source_pages` | string | 否 | 版式摘要：A4/横向节数/章节数/表格数/图片数 |
| `project.name` | string | 是 | 项目名称，逐字照抄封面 |
| `project.purchaser` | string | 是 | 招标人 |
| `project.organizer` | string | 否 | 组织/代理单位 |
| `project.category` | string | 否 | 标的类别，如「箱式变压器（物资框架采购）」 |
| `document_type` | string | 是 | 如「投标文件（响应格式）」 |
| `bid_validity_days` | int | 否 | 投标有效期天数；原文无则写 null 并进待确认 |
| `chapter_count` | int | 是 | 原文标题数（含重复编号章，不含子表） |

### 正文十节

| 节 | 标题 | 必备内容 | 判定合格的最低标准 |
|---|---|---|---|
| §0 | 给写作智能体的执行指令 | 任务、三类章节做法、硬性规则、废标风险清单 | 硬性规则 ≥8 条且可判真假；废标风险全量 |
| §1 | 项目与文件基线 | 项目名/招标人/组织单位/类别/组成/有效期/偏差原则/币税/版面/待确认项 | 每行标 `[原文]`/`[待确认]` |
| §2 | 章节总表 | `# 章标题 类型 必交 产出形态 数据源 关键风险` | 行数 = 原文标题数 |
| §3 | 逐章写作要求 | 类型与依据、产出物、槽位表、原文骨架、写作要点、校验点 | 固定格式章必须有原文骨架代码块 |
| §4 | 需撰写章节内容框架 | 大纲编号、字数区间、数据来源、写作禁令 | 每章 ≥5 个子条目 |
| §5 | 其余固定格式材料 | 附表、承诺函、说明函及二选一禁令 | 每份材料写清签章 |
| §6 | 附件、签章与装订清单 | `章节 / 必备附件 / 盖章 / 签字` | 覆盖全部章节 |
| §7 | 与资信库的字段映射 | `槽位 / 资信库路径 / 说明` | 路径真实存在或标"待建" |
| §8 | 待确认项 | `# / 内容 / 影响章节 / 获取途径` | ≥5 行；`tender_doc` 槽位全覆盖 |
| §9 | 解析说明 | 对象特征、步骤、覆盖度、已知局限 | 覆盖度须说明"哪些章为空、为何" |

### 写作约定

- `[原文]` 直接来自格式文件；`[推断]` 由语义推导；`[待确认]` 必须回查。
- 槽位写 `{{槽位名}}`，缺失值写 `【待招标文件确认】` 或 `【待补：xx】`。
- 固定格式章的原文骨架放 fenced code block（`text`），只把空位替换为槽位。
- 不写空话（"力求专业""语言优美"），只写可执行的规则与可判定的校验。

---

## 二、JSON 文件规范

### 顶层结构

```json
{
  "template_id": "CNPC-YN-XFBD-2026-01",
  "template_version": "1.0",
  "generated_at": "2026-11-17",
  "doc_role": "机器可读索引；人类可读正文见同目录 标书写作要求模版.md",
  "source": { "file": "...", "sha256": "...", "stored_at": "...", "layout": { } },
  "project": { "name": "...", "purchaser": "...", "organizer": "...", "category": "...",
                "document_type": "...", "bid_validity_days": 90,
                "chapter_count": 12, "unit_count": 17 },
  "chapter_types": { "fixed_form": "...", "narrative": "...", "attachment": "...", "conditional": "..." },
  "hard_rules": ["..."],
  "veto_risks": ["..."],
  "chapters": [ ],
  "abnormalities": [ { "type": "...", "detail": "..." } ],
  "pending": ["..."],
  "parse_method": { "version": "1.0", "steps": ["..."], "constraints": ["..."] }
}
```

| 字段 | 必填 | 约束 |
|---|---|---|
| `template_id` / `template_version` / `generated_at` | 是 | 与 md front matter 一致 |
| `source.file` / `source.sha256` | 是 | 与 md 一致；sha256 64 位小写十六进制 |
| `project.name` | 是 | 非空 |
| `project.chapter_count` | 是 | = 原文标题数 |
| `project.unit_count` | 否 | 生成单元数（拆子表后），≥ chapter_count |
| `chapter_types` | 是 | 四类齐全 |
| `hard_rules` | 是 | ≥8 条 |
| `veto_risks` | 是 | 与 md §0.4 同集合 |
| `chapters` | 是 | 非空；见下 |
| `abnormalities` | 否 | 有异常则不得为空 |
| `pending` | 是 | ≥5 条；覆盖所有 `tender_doc` 槽位 |
| `parse_method` | 否 | 记录方法与约束，供技能化复用 |

### chapters[] 单元

```json
{
  "id": "ch07a",
  "no": "七（一）",
  "title": "基本情况表",
  "type": "fixed_form",
  "required": true,
  "fields": [ { "key": "投标人名称", "label": "投标人名称", "source": "credit:1-企业证照基本信息", "required": true } ],
  "table": { "columns": ["..."] },
  "attachments": ["..."],
  "outline": ["8.1 ..."],
  "word_range": [2500, 5000],
  "checks": ["..."],
  "condition": "仅当…时提交",
  "source": "credit:6-企业经营业绩",
  "strategy": "默认无偏差…",
  "sub_items": [ { "id": "ch11a", "title": "...", "note": "..." } ],
  "data_source": ["credit:10-产品技术特性参数表"]
}
```

| 字段 | 必填 | 约束 |
|---|---|---|
| `id` | 是 | 唯一，`ch` 前缀 |
| `no` | 是 | 原文编号，可重复（两个"二、"） |
| `title` | 是 | 原文标题，逐字 |
| `type` | 是 | `fixed_form` \| `narrative` \| `attachment` \| `conditional` |
| `required` | 是 | `true` \| `false` \| `"conditional"` |
| `fields[]` | 视类型 | 每项含 `key` 与 `source` |
| `table` | 视类型 | 表格类必填 `columns`；每行一项目的加 `per_item: true` |
| `attachments[]` | attachment 必填 | 非空 |
| `outline[]` | narrative 必填 | 非空；编号与 md §4 一致 |
| `word_range` | narrative 建议 | `[min, max]` |
| `checks[]` | 是 | ≥2 条短期可判定语句 |
| `condition` | conditional 必填 | 写清触发条件 |
| `source` | 否 | 该章数据主来源（资信库路径或 `project_data`） |

### source 枚举

`source` | `tender_doc` | `project_data` | `manual` | `derived` | `credit:<资信目录>`

不在枚举内的值判为错误。

---

## 三、一致性约束（必须交叉校验）

1. `json.chapters[].no/title` 与 md §2 章节总表逐行一致，数量相同。
2. `json.veto_risks` 与 md §0.4 条目一一对应。
3. 每个 `tender_doc` 槽位在 `json.pending` 或 md §8 有一条对应。
4. `narrative` 单元的 `outline` 与 md §4 小节标题一致。
5. `abnormalities` 每条在 md 对应章有"生成禁令"或说明。
6. md front matter 与 json 顶层同名标量取值相同。
