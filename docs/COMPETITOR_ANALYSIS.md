# 竞品研究与源码对比

- 研究日期：2026-12-13
- 研究方式：GitHub 浅克隆到 `/tmp/biddocument_competitor_research/`，逐项目阅读 README、目录结构、核心脚本与设计文章；Star 数于 2026-12-13 通过 GitHub REST API 实时核验。
- 结论先行：本项目的差距不在"功能多少"，而在**评分矩阵的结构化程度、确定性校验的自动化程度、证据链的可追溯性**。竞品中值得吸收的是"事实表 + 冲突裁决链 + 程序化校验"三件事；不值得吸收的是平台化基础设施（PostgreSQL/Redis/Celery/向量库/Electron）。

## 一、竞品清单

| # | 项目 | 地址 | Star（2026-12-13） | 许可证 | 主要语言 | 备注 |
|---|---|---|---|---|---|---|
| 1 | anthropics/skills | https://github.com/anthropics/skills | 207,575 | 未声明（仓库内 THIRD_PARTY_NOTICES） | Python | 官方 Skill 规范与示例集合 |
| 2 | agentskills/agentskills | https://github.com/agentskills/agentskills | 28,104 | Apache-2.0 | Python | Agent Skills 规范文档与 `skills-ref` 参考实现 |
| 3 | obra/superpowers | https://github.com/obra/superpowers | 337,025 | MIT | Shell | Skill 工程方法论（TDD for skills）与 hooks |
| 4 | FB208/OpenBidKit_Yibiao | https://github.com/FB208/OpenBidKit_Yibiao | 3,473 | AGPL-3.0 | JavaScript | Electron 标书工具，含 Skill 目录 |
| 5 | guangshu100/BidMaster-Pro | https://github.com/guangshu100/BidMaster-Pro | 506 | AGPL-3.0 | Python | FastAPI + LangGraph + RAG 平台 |
| 6 | zeronezer/bidcraft | https://github.com/zeronezer/bidcraft | 57 | Apache-2.0 | Python | LLM Wiki 路线，7 篇设计文章价值高 |
| 7 | opendatalab/MinerU | https://github.com/opendatalab/MinerU | 85,138 | NOASSERTION（AGPL 系，需逐文件确认） | Python | PDF/扫描件版面还原，可云服务 |
| 8 | docling-project/docling | https://github.com/docling-project/docling | 71,908 | MIT | Python | 文档结构解析，表格/阅读顺序 |
| 9 | microsoft/markitdown | https://github.com/microsoft/markitdown | 201,329 | MIT | Python | 多格式转 Markdown |

许可证结论：Apache-2.0 / MIT 项目的**设计思想与规范**可直接吸收，代码片段如直接复制需保留署名；AGPL-3.0（OpenBidKit、BidMaster）**不复制任何代码**，只吸收架构思路，避免传染性许可证风险。

## 二、Skill 规范研究（1-3）

### 实际读过

- `anthropics-skills/spec/agent-skills-spec.md`（内容已外链至 agentskills.io/specification）
- `anthropics-skills/skills/<name>/SKILL.md`（docx、doc-coauthoring 等目录结构）
- `agentskills/docs/specification.mdx`、`docs/skill-creation/best-practices.mdx`、`docs/skill-creation/optimizing-descriptions.mdx`、`docs/skill-creation/evaluating-skills.mdx`、`docs/skill-creation/using-scripts.mdx`
- `superpowers/skills/writing-skills/SKILL.md` 及其 `references/*.md`（discovery、bulletproofing、anthropic-best-practices）
- `superpowers/hooks/`、`superpowers/scripts/`、`superpowers/tests/`

### 可借鉴的具体实现

1. **目录约定**（`agentskills/docs/specification.mdx`）：`SKILL.md` 必需，`scripts/`、`references/`、`assets/` 可选。本项目已有 `scripts/`、`references/`、`examples/`（等价 assets），结构合规，**不需要改目录名**。
2. **frontmatter 字段**：`name`（≤64 字符、小写+连字符、与目录同名）、`description`（≤1024 字符，写清"做什么+何时用"）、`license`、`compatibility`、`metadata`、`allowed-tools`。本项目的 `bid-writing-suite` 用了 `name`/`description`/`whenToUse`，其中 `whenToUse` 非标准字段 → 合并进 `description` 作为触发词，避免其他 Agent 平台忽略。
3. **description 写法**（`optimizing-descriptions.mdx`）：以触发条件与用户原话为中心，包含关键词与症状，不要概括工作流。superpowers 更激进：`description` 只写 "Use when..."，不写流程摘要，理由是"agent 读了摘要就会照摘要执行而不读正文"。本项目 description 过长且包含流程摘要 → 精简为"做什么 + 触发词"，流程留在正文。
4. **渐进式加载**：主 `SKILL.md` 控制在 ~500 行内，重内容拆到 `references/`，用相对路径引用。本项目主文件 199 行，已达标；但 `references/` 中存在与旧技能重复的 12 份文件，需要去重。
5. **脚本调用方式**（superpowers writing-skills）：一律通过解释器调用（`python scripts/x.py`），不要依赖可执行位 —— 与本项目现有写法一致，保持。
6. **Skill 质量测试**（superpowers）：把 skill 当 TDD 对象，用"无 skill 基线与有 skill 对照"验证。落地方案：本项目用确定性脚本 + 合成样例做回归（见 Phase 4），不为每个 skill 建压力场景。
7. **反模式清单**（superpowers）：不写叙事性案例、不做多语言示例、不在流程图中写代码、不用无意义标签。本项目的 references 里有项目特定叙事（真实项目名、真实金额）→ 已脱敏。

### 不适合引入的复杂设计

- superpowers 的全套 hooks、subagent 压力测试矩阵、micro-test 打分流程——对单人本地 Skill 过重，保留"合成样例回归 + 确定性校验"即可。
- anthropics/skills 仓库中按平台分发的多语言 README 与 CI 打包脚本——本 Skill 目标是单一 Agent 环境可用，不做多平台分发工程。

## 三、标书业务研究（4-6）

### OpenBidKit_Yibiao（AGPL-3.0，只吸收思路）

实际读过：`README.md`、`AGENTS.md`、`使用说明/`、`.agents/skills/yibiao-user-manual/SKILL.md`、`client/electron/services/bidSectionExtractionTask.cjs`、`bidDocumentAdjustmentContext.cjs`、`bidDocumentExportFailure.cjs`。

- **招标解析**：先把原始文档转 Markdown，带行号切块，再用 LLM 按块提取"标段范围/包含区间/证据行号"，返回 `{sections, includeRanges, evidence}`。→ 值得吸收：**解析结果必须带行号/页码证据**。
- **上下文构建**：把"项目目录、正文根目录、招标文件、商务底稿、规则页码表、原方案"作为权威输入路径显式注入，而不是让模型自己找。→ 值得吸收：我们的分析脚本应输出一份"上下文清单"供写作阶段引用。
- **导出失败处理**：失败时定位阶段、列出问题小节、保留现场，不靠删内容规避报错。→ 值得吸收：Word 生成失败要给出"哪一章/哪个表"的定位信息。
- 不足：Electron + SQLite 平台化，与"轻量 Skill"定位相反，不引入。

### BidMaster-Pro（AGPL-3.0，只吸收思路）

实际读过：`README.md`、`services/check/skills/disqualification_check_skill.py`、`services/generate/skills/content_gen_skill.py`、`services/format/skills/bid_docx_export_skill.py`、`core/`。

- **废标检查**：三轮（提取条款 → 逐项比对 → 补充定稿），条款区分 `invalidBid`（资格性）与 `rejectionItem`（符合性），输出 `risk_level`、`has_critical_issues`、逐项 `response_found/response_quality`。→ 值得吸收：**废标项分类 + 逐项响应状态 + 风险等级**这三个字段。
- **章节生成**：支持多模式、章节上下文、强制要求、字数控制、截断续写。→ 部分吸收：字数与续写由提示词解决，不引入其生成服务。
- **文档导出**：接收大纲 + 正文 + 项目事实 + 封面 + 格式配置，递归生成章节。→ 我们的 `generate_from_template.py` / `render_docx.py` 已覆盖，不复制。
- 不足：LangGraph + ChromaDB + Redis + Celery + PostgreSQL，21 项检查写死在平台里。→ 不引入；我们把检查规则做成"从招标文件提取 + 确定性校验"的规则清单。

### BidCraft（Apache-2.0，设计文章价值最高）

实际读过：`README.md`、`思路/01-…07-*.md`、`docs/`、`tests/`。

- **LLM Wiki 而非 RAG**：标书编制需要"结构化怎么写"的知识页，切片检索给不了。→ 吸收：企业资料与写作知识按"主题页"组织，而不是向量切片。
- **事实表 `global_fact`**：字段 `fact_key/value/unit/source_file/source_location/confidence/applicable_lots/category/status/edited/version`；生成时全量注入，数字必须来自事实表或原文，找不到标 `[待补充]`。→ **这是最值得吸收的设计**，直接对应任务要求的"评分点记录来源页码""不虚构"。
- **冲突裁决链**：`本项目文件原文 > 本项目事实表 > 历史知识页/工法`；上下文优先级 `用户本次要求 > 用户偏好 > 项目原文 > 事实表 > 知识页`。→ 吸收为我们的 `content-evidence-rules.md` 硬规则。
- **确定性交给代码**：事实去重、版本管理、标段过滤、父子章节去重、评分类章节正则过滤、表格行裁剪。→ 吸收：新增 `scoring_matrix.py` 做覆盖与分值合计校验；`check_bid.py` 扩充一致性校验。
- **取材摘要 `used`**：每章记录引用了哪些素材（`experiences/knowledge_pages/file_snippets/methods/fact_count`）。→ 吸收：生成时输出 `章节级取材清单`，支持追溯。
- **定稿核验**：声称"已生成"必须有本轮工具成功记录，剥除模型伪造的 ✓ 标记。→ 吸收：脚本输出版本号与文件哈希，不接受模型自述。
- 不足：FastAPI + PostgreSQL + 前端，平台化，不引入。

## 四、文档处理研究（7-9）

| 项目 | 结论 | 是否引入 |
|---|---|---|
| MinerU | 扫描件/复杂版面最强，但依赖重（PyTorch 系）、许可证需逐文件确认（NOASSERTION） | 不引入为默认依赖；保留 OCR 可选适配点，已有 `needs_ocr` 优雅降级 |
| Docling | MIT，结构解析与表格识别好，依赖中等 | 不引入为默认依赖；解析适配层预留接入点 |
| MarkItDown | MIT，多格式转 Markdown，轻 | 可选：仅在用户已安装时作为补充转换器 |

原则：**默认零新增重依赖**。现有 `python-docx + openpyxl + pypdf + PyMuPDF` 覆盖 docx/xlsx/文字 PDF；扫描件走可选 OCR。解析器做成可替换适配（已有 `extract.py` 的格式分支），新增格式不改核心流程。

## 五、竞品对比矩阵

| 维度 | 本项目（升级前） | Anthropic/AgentSkills | Superpowers | OpenBidKit | BidMaster | BidCraft | 本项目改进方向 |
|---|---|---|---|---|---|---|---|
| Skill 规范 | 单 SKILL.md + references + scripts，frontmatter 含非标准 `whenToUse` | 规范定义者 | 方法论 + hooks | 单 skill + references | 平台内 skill 引擎 | 非 skill 形态 | 符合规范，修正 frontmatter，去重 references |
| 招标解析 | docx/xlsx/文字 PDF，扫描件降级 | — | — | Markdown 切块 + LLM + 行号证据 | 多解析器 + MinerU | MinerU | 解析结果统一带页码/行号证据 |
| 评分分析 | 正文分析里有评分办法，无独立评分矩阵结构 | — | — | — | 评分矩阵对照表 | 评分项结构化 + 覆盖率/总分校验 | 新增 `scoring_matrix.py`，字段对齐竞品 |
| 企业资料 | `enterprise_data.py` 七步识别 + 目录约定 | — | — | 企业知识库（文件） | RAG + ChromaDB | LLM Wiki 主题页 | 增加资料索引与"按评分项检索"，不引入向量库 |
| 投标策略 | 有写作要求模版，无独立竞争优势分析步骤 | — | — | — | 有 | 有 | 新增"竞争优势分析"步骤与模板 |
| 章节规划 | 模版驱动 + 类型框架 | — | — | 大纲生成 | 大纲生成 | 编排状态机 | 评分项→章节映射表 |
| 内容生成 | 逐章 md + 两册装配 | — | — | LLM 生成 + 调整 | 多模式 + RAG + 续写 | 逐章 + 事实注入 | 注入事实表与取材清单 |
| 合规检查 | `check_bid.py` 一致性 + 避坑清单 | — | — | 废标检查 | 21 项 + 三轮 | 确定性校验 | 废标项分类 + 风险等级 + 确定性检查 |
| 证据链 | 槽位 source、证据铁律 | — | — | 行号 evidence | 有引用 | 事实表 + used 摘要 | 评分点/章节级取材清单 |
| Word 生成 | python-docx 两册 + 目录页码定稿 | — | — | 导出失败定位 | docx 大纲递归 | — | 生成后回读校验（已有 check_output） |
| 质量评估 | `evaluate_bid.py` 结构化评分 | — | — | — | 重复率/价格 | 覆盖检查 | 增加评分点覆盖率指标 |
| 可维护性 | 5 个技能并存、references 重复 | 规范清晰 | 方法论重 | Electron 重 | 平台重 | 平台中 | 收敛为单一 canonical 技能 + legacy 归档 |

## 六、吸收清单（落到本项目）

| 序号 | 吸收内容 | 落地文件 | 来源 |
|---|---|---|---|
| 1 | frontmatter 规范化（去掉非标准字段，description 精简+关键词） | `.skills/bid-writing-suite/SKILL.md` | agentskills spec |
| 2 | 评分矩阵数据结构（评分点编号/内容/分值/条件/原文/页码/资料/完整度/策略/章节/状态） | 新增 `scripts/scoring_matrix.py` + `references/scoring-strategy.md` | BidCraft 评分项、BidMaster 评分矩阵 |
| 3 | 事实表与冲突裁决链 | `references/content-evidence-rules.md` 增补"事实优先级" + `scripts/enterprise_data.py` 增加事实清单输出 | BidCraft |
| 4 | 废标项分类与风险等级 | `scripts/check_bid.py` 增补 `invalid_bid` / `rejection_item` 分类与 `risk_level` 输出 | BidMaster |
| 5 | 章节级取材清单 | `scripts/generate_from_template.py` 输出 `取材清单.json` | BidCraft `used` |
| 6 | 竞争优势分析步骤 | 新增 `references/competitive-advantage.md` + `scripts/advantage_report.py` | 本项目需求 + BidMaster |
| 7 | 解析证据（页码/行号） | `scripts/analyze_body.py`/`extract.py` 输出 `evidence` 字段 | OpenBidKit |
| 8 | references 去重与 legacy 归档 | `.skills/` 结构调整 | 本项目审计 |

## 七、明确不引入

- PostgreSQL / Redis / Celery / MinIO / ChromaDB / LangGraph / Electron / FastAPI 管理端。
- 多 Agent 编排、插件注册中心、抽象工厂、消息队列。
- 为"未来可能的 SaaS 化"预留的多租户、RBAC、计费。
- 竞品中 AGPL 代码的直接复制。

## 八、研究局限

- MinerU / Docling / MarkItDown 未做本地部署实测，仅核验元数据、README 与依赖描述；结论基于"默认零新增重依赖"原则。
- OpenBidKit 为 blobless 克隆，未逐文件通读全部业务代码，结论基于其服务层入口与文档。
- Star 数为 2026-12-13 快照，会变化。

---

## 第三轮补充（2026-12-13）

第二轮已完成 10 个仓库的源码级研究（Anthropic Skills、Superpowers、Addy Osmani、OpenAI Skills、MinerU、Docling、Unstructured、OpenBidKit、BidMaster-Pro、BidCraft），Star/许可证/研究日期与逐项吸收/拒绝清单见 `docs/SECOND_ROUND_COMPETITOR_ANALYSIS.md`。

第三轮据此落到两处真实改动：

1. **文档解析**：只吸收 MinerU 的"页码 locator"、Docling 的"统一中间表示"、Unstructured 的"元素元数据（页码/类型）"，不引入其运行时依赖；`extract.py` 保持 python-docx/openpyxl/pypdf。
2. **资料与证据**：借鉴 BidCraft 的"全局事实表 + 评分项结构化 + 数字一致性"，实现为轻量 JSON 索引与 `evidence_store.py`（状态机而非数据库）。

未采用：Electron/Web 评审界面、LangGraph/向量库/PostgreSQL/Redis、多 runtime 插件打包。


## 2026-12-14 评分证据复核

| 对照项目 | 可借鉴的能力 | 本轮在标书 Skill 中的落地 |
| --- | --- | --- |
| [OpenBidKit Yibiao](https://github.com/FB208/OpenBidKit_Yibiao)，约 3,500 星 | 标书写作、企业知识库和废标检查 | 把企业资料检索、人工核验和标书成稿串起来。正文只有在本项证明全部通过复核后才列出证明来源。 |
| [BidMaster-Pro](https://github.com/guangshu100/BidMaster-Pro)，约 500 星 | 解读和逐项合规检查 | 将材料核验细化到每个评分点。合同和验收需同时提供时，单份可用原件无法让该项通过。 |
| [Docling](https://github.com/docling-project/docling)，约 72,000 星 | [结构化文档与来源位置](https://docling-project.github.io/docling/concepts/docling_document/) | 在轻量 JSON 中保存原件相对路径、版本指纹和页、工作表或行定位，写作时可以回到原件核对。 |
| [Anthropic Skills](https://github.com/anthropics/skills)，约 208,000 星 | [基于可观察结果的评测](https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md#running-and-evaluating-test-cases) | 用合成资料检查同哈希副本、同名异版、条款变化、原件替换和过期时的状态，以及未经核验的证明无法进入生成稿。 |

真实资料目录中有大量 DOCX 解包媒体，混入候选时会放大重复和误匹配。索引默认跳过 `media` 子目录并保留独立扫描图。有特殊目录约定时，可用 `--include-media` 恢复扫描。候选阶段按内容指纹去重，证明复核按评分条款指纹和原件版本单独保存。运行仍由 Skill 内的本地脚本和人工核验组成。
