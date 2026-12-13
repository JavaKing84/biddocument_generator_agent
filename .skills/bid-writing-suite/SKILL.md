---
name: bid-writing-suite
description: 投标/标书全流程技能。当用户给出招标/采购文件或响应格式，要求解析招标文件、拆解评分标准、建评分矩阵、匹配企业资料与竞争优势、写标书、生成投标文件/响应文件、商务标/技术标、缺项清单、开标前自查、废标检查、Word 排版质检时使用；提到评分办法、技术参数、偏离表、业绩、资质、盖章、目录页码等片段时也应查阅。
---

# 标书全流程一体技能（bid-writing-suite）

把**一套招标/采购文件 + 企业资信 + 项目决策值**变成**可交付的投标文件**。本技能是四个成熟技能（招标识别分析、写作方法与合规、模版驱动生成、原格式保真生成与缺项闭环）的整合版，全部规则与脚本自包含，可直接接入其他 Agent 平台。

核心原则：**格式归招标方，事实归企业库与招标文件，缺口一律显性标注**。不编造业绩、证书、参数、金额、人员——每句话都能追到来源，每个空格都知道缺什么。

## 0. 快速上手（首次使用）

```bash
# 1) 安装依赖（Python 3.9+；OCR 为可选）
python -m pip install -r requirements.txt

# 2) 运行自检（只使用虚构企业和临时目录，不读真实资料）
python scripts/self_test.py
```

自检验证：SKILL.md 与引用完整、13 个核心脚本就位、企业事实回填、缺项三列表、技术暗标匿名与版式。自检通过后再开始真实项目。

## 1. 何时用 / 何时不用

**用**：
- 拿到招标/采购文件（docx/xlsx/文字 PDF/扫描件，可多份），要解析出关键条款、否决条款、技术参数、评分办法、采购类型；
- 要把招标文件变成可复用的《标书写作要求模版》；
- 已有模版或响应格式，要生成**商务标书 + 技术标书**（两册独立）、缺项清单、填写表单；
- 要做开标前自查、废标排查、目录页码定稿。

**不用**：
- 只咨询"某章怎么写"且不涉及具体项目 → 直接读 `references/chapter-writing.md` 回答即可；
- 已有成品标书只需排版 → 只用 `references/format-spec.md` 与 render 脚本。

## 2. 全流程总览（六阶段流水线）

```text
阶段① 识别分析 ──→ 阶段② 种类定口径 ──→ 阶段③ 评分矩阵/优势/任务卡 ──→ 阶段④ 数据准备 ──→ 阶段⑤ 生成标书 ──→ 阶段⑥ 质检闭环
run_analyze.py      tender-types.md      scoring_matrix.py /            make_form.py /       generate_bid.py 或    check_bid.py /
（正文分析+模版）    三问识别法           advantage_report.py /          run_generate.py      run_generate.py       evaluate_bid.py /
                                        chapter_plan.py                企业资信准备          （--plan 消费）        finalize_navigation.py /
                                                                                                                  verify_docx.py
```

- 每阶段的产出都是下一阶段的输入契约；信息不足时**停下来问**，不臆造；
- 阶段③是"得分主线"：评分点 → 分值 → 章节 → 企业资料 → 策略，一环断掉就补件，不要直接开写；
- 阶段④⑤⑥有脚本支撑，阶段②③包含写作决策——**先选对口径、先对齐评分点，再动笔**。

## 3. 阶段①：识别与分析招标文件

**输入**：一套招标/采购文件（采购公告、须知、技术规范书、评标办法、合同条款、投标/响应文件格式等）。

```bash
# 一键编排：扫描目录 → 多格式提取 → 正文解析 + 格式解析
python scripts/run_analyze.py --dir <招标文件目录> --out <项目输出目录>
# 或逐份：python scripts/extract.py 文件.docx --json a.json --md a.md
```

**产出两份契约文件**（下游所有阶段的输入）：
- `正文分析.md/.json`：客观事实——项目信息、关键条款（有效期/保证金/近年年限/联合体）、否决条款、技术参数（含★项）、评分办法、**采购类型（工程/货物/服务）**；
- `标书写作要求模版.md/.json`：逐章写作要求 + verbatim 原文骨架 + 槽位字典（每个槽位标 source）+ 校验点 + 待确认项。

**关键规则**（详见 `references/writing-requirements-schema.md`）：
- 文件先按关键字归类（公告/须知/技术规范/评分/格式），一个 docx 混装多内容时按内部标题切分；
- 章节四类定性：`fixed_form`（只填空，逐字沉淀 verbatim）/ `narrative`（按规格书和评分要求写正文）/ `attachment`（材料清单+索引）/ `conditional`（写清触发条件）；
- 否决语句（"否决/废标/无效/不予受理"）一条不漏；格式模版≠招标正本，须知/评标办法/规格书缺失时标"未提供"并进待确认，**禁止推断**；
- 槽位命名用中文名词短语、全文同名；`tender_doc` 类槽位值写 `【待招标文件确认】`。

## 4. 阶段②：识别标书种类（写作前定口径）

**用三问识别法**（详见 `references/tender-types.md`）：
1. 标的物是什么（工程/货物/服务）→ 定技术标写什么方案；
2. 谁在采购、按什么规则（招标体系/政采八种方式/企业集中采购/国际招标）→ 定文件名称、评审判定、报价口径；
3. 履约模式是什么（施工总承包/EPC/勘察设计监理）→ 定技术标骨架。

口径差异直接影响写法，例如：企业框架协议招标**只报单价/费率不报总量**；国际招标境外货物以 **CIF/CIP** 计评标价；EPC 技术标"先讲怎么管再讲怎么干"；政采非招标方式更看**逐条响应性**。同一项目多标段按标段分别判定；文件名与内容冲突时以评审办法章为准并当场提示操作者。

## 5. 阶段③：评分矩阵与竞争优势（得分主线）

### 5.1 评分矩阵（必做）

把评分办法变成可核对的矩阵，再决定每章写什么、写多深。

```bash
# 已有结构化评分标准（推荐）
python scripts/scoring_matrix.py --scoring 评分标准.json --template 标书写作要求模版.json --out 评分矩阵
# 只有正文分析时，脚本会从评分办法文本中尽力提取评分点
python scripts/scoring_matrix.py --analysis 正文分析.json --template 标书写作要求模版.json --out 评分矩阵
```

产出 `评分矩阵.json/.md`，每个评分点包含：编号、分类、分值、评分内容、得分条件、招标原文、证据（文件/页码）、企业资料、完整度、策略、**对应章节**、状态。

校验规则（退出码 1 会阻断）：
- 分值合计 ≠ 招标总分 → **阻断**，说明评分点漏提或重复；
- 评分点未落章 → **阻断**（`--allow-unmapped` 可放行，但要在报告中说明）；
- 评分点缺招标原文证据、企业资料缺失 → 警告，按清单补件。

### 5.2 竞争优势分析（必做）

```bash
# 企业资料索引（只读文件名+指纹；增量扫描用 --cache 旧索引）
python scripts/enterprise_index.py --dir <企业资料目录> --out 企业资料索引.json [--cache 旧索引.json]
# 评分点 → 企业证据匹配（VERIFIED/PENDING/MISSING/EXPIRED/CONFLICT/NOT_REQUIRED）
python scripts/evidence_store.py --index 企业资料索引.json --scoring 评分矩阵.json \
    [--facts 企业事实.json] [--review 私有目录/evidence_review.json] \
    [--today YYYY-MM-DD] --out 评分矩阵_含证据
python scripts/advantage_report.py --facts 企业事实.json --scoring 评分矩阵_含证据.json [--profile 企业资料索引.json] --out 竞争优势
```

索引默认跳过 `media` 子目录，保留独立扫描图。首次匹配后按 [证据核验记录](references/content-evidence-rules.md) 核对原件。用投标截止日作为 `--today` 重跑匹配。只有当前条款和全部原件通过逐项复核时，生成稿才展示企业证明及原件定位。MISSING 补件，EXPIRED 换有效材料，CONFLICT 人工裁决。

产出 `竞争优势.json/.md`：按资质/业绩/人员/技术/财务/服务/信誉七个维度，列出待复核的优势线索、资料来源和可能对应的评分点；资料缺失的维度进"资料缺口"，写【待补】，**不得用行业通用说法替代企业事实**。规则详见 `references/competitive-advantage.md`。

### 5.3 章节任务卡（把评分点接进生成流程）

```bash
python scripts/chapter_plan.py --scoring 评分矩阵.json --template 标书写作要求模版.json \
    [--advantage 竞争优势.json] --out 章节任务卡
```

产出 `章节任务卡.json/.md`：按章节聚合评分点、分值、得分条件、招标原文证据、企业证明、证据状态与优势/缺口。**生成阶段必须消费它**（路径 A 的 `--plan`），否则"评分点全覆盖"只是纸面覆盖。

## 6. 阶段④：准备数据（企业事实 + 项目决策值）

**企业事实**（支持三种载体，任选其一）：
- 单个 JSON：结构见 `examples/enterprise_facts.example.json`；
- YAML 字典（enterprise_catalog.yaml）；
- 约定目录：默认从 `data_workspace/enterprise_credit_data/` 等位置自动查找，也可用环境变量 `BID_WORKSPACE` 指定；目录结构见 `references/field-mapping.md`。

**项目决策值**（必须由人给定，禁止模型生成）：
- 数值类：投标报价、税率、交货期、签署日期；
- 条件布尔量：是否委托代理人、是否联合体投标、是否代理商投标、是否有失信行为；
- 字段样例见 `examples/example-project-data.json`。

```bash
# 生成缺失项填写表单（HTML，★必填+格式校验+图片粘贴）
python scripts/make_form.py --template 标书写作要求模版.json --out 待填清单
```

**证据铁律**（详见 `references/content-evidence-rules.md`）：只有来源明确、字段匹配、适用、可读、有效的数据才写入；失效/冲突/不可读不得当确定内容；缺失统一标 `【待补：<来源>】`；招标应给而未给的标 `【待招标文件确认】`。

## 7. 阶段⑤：生成标书（两条路径，按输入选择）

### 路径 A：模版驱动（已有《标书写作要求模版.json》时，推荐）

```bash
# 一键：生成逐章 MD（商务/技术拆分 + 类型感知 + 按评分点分节）→ 装配两册 docx → 回读校验
python scripts/run_generate.py --template 标书写作要求模版.json --project 项目数据.json \
    --plan 章节任务卡.json --out <项目目录> [--type 货物] [--destroy-input]
```

产出：`商务标书.docx` + `技术标书.docx`（+ 逐章 md、`00_生成清单.md`、`00_数据上下文.json`、`00_取材清单.json`）。规则：
- **fixed_form 只填空**：verbatim 里条款、编号、落款位一字不改；
- **企业资信回填**：`--credit` 指向企业资料目录时，只回填可映射且 status=confirmed 的稳定字段（名称/信用代码/法人/注册资本等），冲突以受治理字典为准并提示核对；本次招标动态项（报价/日期/代理人）仍由项目数据给；
- **取材清单**：`00_取材清单.json` 逐章记录哪些槽位来自企业资信、哪些来自项目数据、哪些仍是占位，便于逐章追溯；
- **条件章按布尔量二选一/跳过**：无委托代理人→出身份证明；true→出授权委托书；非联合体→不产出联合体协议；非代理商→不产出制造商授权书；
- **类型感知**：工程/货物/服务的"需撰写章"框架自动注入（type_frameworks.py）；
- **三处一致**：投标函报价=报价表报价；税率、交货期同值；落款日期统一；
- **评分点分节**：传 `--plan` 时，技术/服务等 narrative 章按评分点出小节（标题贴评分措辞），并写明得分条件、招标依据页码、企业证明；**评分点不再只活在报告里**；
- **Word 回读**：`render_docx.py` 生成目录域、页眉、页脚页码，并在保存后重新打开校验标题/表格数量；再用 `verify_docx.py` 出校验报告；
- `--destroy-input`：生成后销毁已填数据（隐私保护）。

### 路径 B：原格式保真（有可编辑 DOCX 响应格式时）

```bash
python scripts/bid_suite.py generate --tender <响应格式.docx> --outdir output/<项目名> --enterprise-data <enterprise_facts.json> [--blind-technical] [--complete-tender-provided]
```

产出：`待完善投标文件.docx` + `缺项清单.docx`（"编号｜缺了什么｜填在哪里"三列）+ gaps.json 等。规则（详见 `references/format-fidelity-rules.md`）：
- 保留原文、编号、表格和顺序，**不用通用模板替换当前格式**；正文缺位写黄色 `【缺项Gnnn：短名称】`，不猜表、不代签；
- 技术暗标加 `--blind-technical`：不插目录页码、黑色宋体四号、30 磅行距（**每项目暗标要求可能不同，须核对原文后再生成**）；
- 补件闭环：新材料先经证据核验再销项，保留原 G 编号历史；完整规则见 `references/gap-rules.md`。

### 写法质量（两条路径通用）

- 各章怎么写、篇幅措辞 → `references/chapter-writing.md`；现成骨架模板 → `references/chapter-templates.md`；
- 版式规范（纸张/字体/页码/装订/密封/签章） → `references/format-spec.md`；
- 模版驱动的逐章 md 装配 docx：`python scripts/render_docx.py --out 生成结果/商务标书 --title <项目>`；输出载体取舍 → `references/载体对比.md`。

## 8. 阶段⑥：质检、缺项闭环与交付

```bash
python scripts/check_bid.py --template 标书写作要求模版.json --project 项目数据.json --out 生成结果/   # 模版驱动自检（0 error 才过）
python scripts/check_bid.py --template ... --project ... --out ... --scoring 评分矩阵.json --veto 废标条款.json --report 检查报告.json  # 叠加评分覆盖与废标风险分级
python scripts/bid_suite.py evaluate --docx 待完善投标文件.docx [--rubric 评分标准.json]              # 结构化评分
python scripts/bid_suite.py finalize --docx 待完善投标文件.docx --pdf 渲染.pdf                        # 取得渲染 PDF 后定稿目录页码
python scripts/verify_docx.py --docx 商务标书.docx --report 校验报告.json                             # 最终 DOCX 回读校验（必做）
```

**开标前自查**：按 `references/rejection-pitfalls.md` 逐条打勾——法定否决 7 类、七大高频雷区、资格/商务/技术/报价/电子标/纸质标六维清单、三级审核。
**补件闭环**：新材料→证据核验→替换对应缺项标记→保留 G 编号历史→重跑缺项双向校验→更新目录页码；未通过核验不得仅因文件存在就销项。

## 9. 硬性规则（全流程、所有种类一律适用）

1. **招标（采购）文件优先于一切模板与惯例**：有规定就照办，冲突时以原文为准。
2. **逐条响应、不遗漏、不自创**：章节顺序不调换、编号一一对应；★条款只能无偏离或正偏离。
3. **零编造**：证书编号、金额、日期、业绩、人员一律可核；读不到就留空标注缺失，绝不虚构。
4. **身份信息必给**：法定代表人（单位负责人）的姓名、职务、**身份证号**及**身份证正反面复印件/扫描件**必须始终提供；若有委托代理人，代理人身份信息同样必给，且授权委托书须**同时载明双方身份证号**；不得因是否委托而省略。
5. **技术标与商务标分两个独立文件**：各自成册、分开装订密封；报价可独立成册或归入商务标；**两册目录各自独立编号、各自从"一/1"起算，严禁技术标接续商务标编号**（不得出现技术标从"七/八"开始）；页码可连续，章号不连号。
6. **版面分页**：每册有独立封面页；目录页单独占一页；每个板块、每章之间另起一页，不得无缝衔接。
7. **缺失信息先分清影响**：只影响内容、不影响布局的 → 留空后填（标 `【缺：…｜需：…｜补到：…】` 或 G 编号）；**影响布局/版式/结构的（封面项目名、报价、章节编号、表格行数、页码、分册）→ 属于错误，必须当场提出**，不得静默留空。
8. **隐私保护**：用户填入的敏感信息用于回填后即销毁（`--destroy-input`），不留存。

## 10. 统一脚本入口与清单

统一入口：`python scripts/bid_suite.py {generate|analyze|form|run-generate|render|verify|finalize|evaluate|check} [参数...]`

| 脚本 | 依赖 | 作用 |
| --- | --- | --- |
| `run_analyze.py` / `extract.py` | python-docx、openpyxl、pypdf（OCR 可选） | 一键解析招标文件 → 正文分析 + 格式结构 |
| `analyze_body.py` / `analyze_format.py` | 同上 | 正文解析（条款/否决/参数/评分）、格式解析（章节/槽位） |
| `check_output.py` | 纯标准库 | 写作要求模版自检（0 error 才过） |
| `scoring_matrix.py` | 纯标准库 | 评分矩阵：评分点 → 分值 → 章节映射，校验总分与覆盖度 |
| `chapter_plan.py` | 纯标准库 | 章节任务卡：评分点按章聚合，生成阶段用 `--plan` 消费 |
| `advantage_report.py` | 纯标准库 | 竞争优势分析：优势维度、证据路径、资料缺口（可接企业资料索引） |
| `enterprise_index.py` | 纯标准库 | 企业资料索引：分类、sha256 指纹、有效期推断、增量复用、同名/重复冲突 |
| `evidence_store.py` | 纯标准库 | 评分点 → 企业证据：证据状态（VERIFIED/PENDING/MISSING/EXPIRED/CONFLICT/NOT_REQUIRED）与完整度 |
| `veto_from_analysis.py` | 纯标准库 | 正文分析 → veto.json：否决项分类、严重度、关键词、页码证据 |
| `verify_docx.py` | python-docx | 最终 DOCX 回读校验：标题/表格/页面/页脚页码/残留占位 |
| `make_form.py` | 纯标准库 | 缺失项填写指引表单（HTML + 可选 Word） |
| `run_generate.py` / `generate_from_template.py` | 纯标准库 | 模版驱动生成：逐章 md、商务/技术拆分、类型感知 |
| `render_docx.py` | python-docx | 逐章 md 装配成册 docx |
| `check_bid.py` / `type_frameworks.py` / `collect_info.py` | 纯标准库 | 一致性自检（可含评分覆盖与废标风险分级）、类型框架、静态待填清单 |
| `generate_bid.py` / `enterprise_data.py` | python-docx、PyYAML | 原格式保真生成 + 企业事实回填 |
| `gap_report.py` | python-docx | 三列 Word 缺项清单 + 双向校验 |
| `evaluate_bid.py` / `finalize_navigation.py` | python-docx（后者需 PyMuPDF） | 结构化评分、目录页码定稿 |
| `bid_suite.py` / `self_test.py` | 纯标准库（转发） | 统一命令入口、虚构样例自检 |

## 11. 快速导航

| 要做的事 | 读哪个文件 / 跑哪个脚本 |
| --- | --- |
| 解析招标文件、出写作要求模版 | `scripts/run_analyze.py`；模版 schema → `references/writing-requirements-schema.md` |
| 判断这是哪类标书、定写法与报价口径 | `references/tender-types.md` |
| 拆评分标准、建评分矩阵 | `scripts/scoring_matrix.py`；方法 → `references/scoring-strategy.md` |
| 找企业真实竞争优势、补资料缺口 | `scripts/advantage_report.py`；规则 → `references/competitive-advantage.md` |
| 写具体章节、定篇幅措辞 | `references/chapter-writing.md`；骨架 → `references/chapter-templates.md` |
| 定格式、排版、装订、盖章、密封 | `references/format-spec.md` |
| 核验企业事实与证据 | `references/content-evidence-rules.md`；资信库结构 → `references/field-mapping.md` |
| 原格式保真生成规则 | `references/format-fidelity-rules.md` |
| 标缺项、缺项清单、补件闭环 | `references/gap-rules.md`；`scripts/gap_report.py` |
| 避废标、开标前自查 | `references/rejection-pitfalls.md` |
| 输出载体（md/docx/两册拆分）约定 | `references/output-convention.md`、`references/载体对比.md` |

## 12. 失败与降级

| 情况 | 处理 |
| --- | --- |
| 扫描 PDF / 图片 | 需 OCR；未装 PaddleOCR 时标 `needs_ocr` 优雅降级，装好后重跑 |
| `.doc` | 先另存为 `.docx` |
| 无技术规格/评分办法 | 不猜；正文分析标"未提供"，narrative 章给 `[推断]` 框架并进待确认 |
| 缺《标书写作要求模版》 | 先走阶段①解析；或用路径 B 直接吃可编辑 DOCX 响应格式 |
| 模版无 verbatim | 回读源 docx 逐字补骨架 |
| 资信库为空 | 继续生成，credit 槽位填 `【待补：…】`，交付前必须补齐 |
| 投标报价非数值 | 大写换算返回 `【待换算：…】`，人工修正 |
| 无渲染工具 | 仍可生成 DOCX，但不得声称已完成最终视觉验收 |

## 13. 交付门槛（声称完成前必须逐条有证据）

1. `scoring_matrix.py` 退出码 0（分值合计一致、无未落章）；
2. `chapter_plan.py` 已产出且 `run_generate.py --plan` 已消费（生成物中能看到评分点小节）；
3. `check_bid.py` 退出码 0（评分覆盖、废标风险、跨章一致性报告齐全）；
4. `verify_docx.py` 退出码 0（DOCX 可重开、标题/表格数量正常、页脚页码存在）；
5. 未跑过的步骤写"未执行"，不写"已完成"；模型自述不算证据。

生成成功只表示程序校验通过（DOCX 可重开、结构保真、缺项映射闭环），**不等于实际投标合规或视觉无问题**。报价、包号、代理人、技术参数、业绩、声明适用条件、证据材料、签字盖章和最终投标决定仍由使用者负责；必要项未闭环时只能交付"待完善稿"，不得宣称最终合格。
