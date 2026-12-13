# 第二轮竞品源码研究

- 研究日期：2026-12-13
- 研究方式：GitHub 浅克隆（`--depth 1 --single-branch --filter=blob:none`）到 `/tmp/biddocument_second_round_research/`，逐项目阅读 README、目录树、核心实现、Skill 文件与测试；Star/许可证通过 GitHub REST API 于 **2026-12-13** 实时读取。
- 约束：竞品源码未复制进本项目仓库；AGPL 项目只吸收设计，不复制代码。

## 一、清单与元数据

| # | 项目 | Star（2026-12-13） | 许可证 | 语言 | 本地目录 | 研究深度 |
|---|---|---|---|---|---|---|
| 1 | anthropics/skills | 207,584 | 仓库无统一 license 字段，各 skill 目录内附 LICENSE.txt | Python | `anthropics_skills/` | `skills/skill-creator/SKILL.md` 全文、`scripts/aggregate_benchmark.py`、`references/schemas.md`、`agents/grader.md` |
| 2 | obra/superpowers | 337,032 | MIT | Shell/JS | `obra_superpowers/` | `skills/writing-skills/SKILL.md` 全文、`skills/verification-before-completion/SKILL.md` |
| 3 | addyosmani/agent-skills | 124,446 | MIT | JS | `addyosmani_agent-skills/` | `references/definition-of-done.md`、`references/orchestration-patterns.md`、`.claude/commands/*` |
| 4 | openai/skills | 29,532 | 无 license 字段（内部规范仓库） | Python | `openai_skills/` | `skills/.system/skill-creator/SKILL.md` 全文（Progressive Disclosure 章节） |
| 5 | opendatalab/MinerU | 85,140 | NOASSERTION（AGPL 系，需逐文件确认） | Python | `opendatalab_MinerU/` | README 输出/CLI 契约、`docs/en/` 结构 |
| 6 | docling-project/docling | 71,909 | MIT | Python | `docling-project_docling/` | `docling/datamodel/`、`docling/chunking/`、README 架构段 |
| 7 | Unstructured-IO/unstructured | 15,853 | Apache-2.0 | Python | `Unstructured-IO_unstructured/` | `unstructured/partition/`（docx/pdf/pptx/xlsx）、`unstructured/chunking/{title,basic,dispatch}.py` |
| 8 | FB208/OpenBidKit_Yibiao | 3,473 | AGPL-3.0 | JS | `FB208_OpenBidKit_Yibiao/` | `.agents/skills/yibiao-user-manual/SKILL.md` 全文、`references/` |
| 9 | guangshu100/BidMaster-Pro | 506 | AGPL-3.0 | Python | `guangshu100_BidMaster-Pro/` | `skills/check/compliance_check/SKILL.md`、`skills/interpret/tender_interpret/SKILL.md`、服务目录 |
| 10 | zeronezer/bidcraft | 57 | Apache-2.0 | Python | `zeronezer_bidcraft/` | `README.md`、`思路/` 七篇设计文章、`tests/` |

## 二、Skill 工程方向

### 1. anthropics/skills · skill-creator

实际读到的东西（不是 README 摘要）：

- `SKILL.md` 把"创建 skill"定义为一个闭环：**写草稿 → 造 2-3 个真实测试 prompt → 同时跑 with-skill 与 baseline → 定量断言 + 定性评审 → 按失败改写 → 扩测试集**。
- `scripts/aggregate_benchmark.py`：从各 run 的 `grading.json` 聚合出 `pass_rate / time / tokens` 的 mean、stddev、min、max，并给出 with_skill 与 baseline 的 delta（`calculate_stats()` 用样本方差 n-1）。
- `references/schemas.md` 固定了 `grading.json` 的字段名（`text / passed / evidence`）与 `benchmark.json` 的嵌套结构（`configuration`、`result.pass_rate`）。
- `agents/grader.md` 要求"能程序化断言的写脚本跑，不靠肉眼"。

可吸收（轻量版）：
1. `evals.json` 从"问答式用例"升级为"prompt + 可程序化断言 + 期望产物"。
2. 新增评估运行器：对每个场景跑确定性流程，按断言计算 `pass_rate`，输出 JSON + Markdown，不引入 viewer/前端。
3. 保留人工评审栏：竞争力、语言质量等不强行量化。

不吸收：eval-viewer（Web 服务）、`improve_description.py`（依赖 `claude -p` 子进程）、多 iteration 目录与截图评审——对本 Skill 过重。

### 2. obra/superpowers · writing-skills / verification-before-completion

- `writing-skills`：**Skill 即 TDD 对象**——先跑 baseline 看 agent 怎么失败，再写 Skill 关闭这个失败模式；`description` 只写 "Use when..."，**绝不写工作流摘要**（"agent 读了摘要就会照摘要执行而不读正文"）；脚本一律 `python scripts/x.py` 调用，不依赖可执行位。
- `verification-before-completion`：**"没有新鲜验证证据，不许声称完成"**，并列出常见借口对照表（"应该能过"≠证据、"agent 说成功"≠证据）。

可吸收：
1. description 改为纯触发描述，把流程摘要从 frontmatter 移除（本项目 SKILL.md 当前仍混入流水线摘要）。
2. 在 SKILL.md 增加"完成声明门槛"：DOCX 必须回读、检查必须跑命令、不得凭模型自述宣布通过。
3. 脚本调用统一 `python scripts/...`（当前已是）。

不吸收：全套 hooks、subagent 压力测试矩阵、跨 runtime 插件打包（`.claude-plugin`/`.kimi-plugin` 等 8 套）。

### 3. addyosmani/agent-skills

- 仓库主体是 `references/*.md`（definition-of-done、testing-patterns、security-checklist 等）+ `.claude/commands/*`，Skill 本身极薄。
- `definition-of-done.md` 的核心是"**常设质量门槛**"与"**单任务验收标准**"分离：DoD 每次固定复用，不随任务重谈。

可吸收：把"标书交付完成定义"固化为一份可复用的 gate 清单（已部分在 SKILL.md 第 13 节，但缺可勾选结构与证据要求）。

不吸收：其 Web 性能/可访问性/可观测性清单与投标业务无关。

### 4. openai/skills · skill-creator

- **Progressive Disclosure 三级加载**写得很具体：metadata ~100 词常驻、SKILL.md <500 行、references 按需加载；>10k 词的文件要在 SKILL.md 给 grep 检索模式。
- **明确禁止**在 skill 内放 README/INSTALLATION/CHANGELOG 等辅助文档（"只保留 agent 干活所需信息"）。
- **自由度分级**：脆弱/一致性要求高的流程给低自由度（固定脚本），判断类给高自由度（文字指引）。

可吸收：
1. 本项目的 `references/` 已达标；但评估脚本、评分规则要按"确定性交给脚本、判断交给模型"明确分工。
2. 不把项目 README/CHANGELOG 塞进 `.skills/`（当前合规，保持）。

不吸收：`agents/openai.yaml` UI 元数据（本环境不需要）。

## 三、文档解析方向

### 5. MinerU

- CLI 契约 `mineru parse --json` 输出带 **locator**（`doc:.../tier:.../page:N`），可继续 `read`/`search` 指定页；分页读取、按页继续，避免一次吞整本。
- 分级质量档（flash/basic/standard/advanced）+ 本地/远端服务状态查询；Office/HTML 走本地快通道。
- 版面还原 + 表格/公式识别是其核心价值，但依赖模型下载与服务进程。

结论：**不引入为运行时依赖**（体积、模型、服务进程都与"轻量 Skill"冲突）。只吸收两点：解析结果必须带**页码 locator**；大文件按页/块分批读取而不是整本塞入。

### 6. Docling

- 统一文档表示 `DoclingDocument`（`docling/datamodel/document.py`），后端可替换（PDF/DOCX/PPTX/XLSX/图片），`docling/chunking/` 提供基于文档结构的切块。
- 结构清晰：`backend`（格式）→ `pipeline`（版面/OCR/表格）→ `datamodel`（统一表示）→ `chunking`（语义块）。

可吸收：本项目解析层应输出**统一中间表示**（`{file, page, block_type, text, table}`），下游 analyze_body/scoring 只消费这一层，换解析器不动下游。当前 `extract.py` 的 `pages[].text` 已接近，补 block 类型与表格单元格即可。

不引入：docling 依赖链（torch、版面模型）。

### 7. Unstructured

- 按格式分 `partition/*`（docx/pdf/pptx/xlsx/html…），统一输出 elements（Title/NarrativeText/Table/ListItem…带 metadata：page_number、filename、category）。
- `chunking/title.py`：按标题层级切块并保留父标题上下文；`chunking/basic.py`：按长度切块。
- 元数据（页码、文件名、元素类型）是 chunk 的一等公民。

可吸收：评分点/条款抽取时保留 `page_number + element_type`；章节切块保留父标题链，避免"断章取义"。

不引入：其依赖体量与分区模型；本项目继续用 python-docx/openpyxl/pypdf。

## 四、标书业务方向

### 8. OpenBidKit_Yibiao（AGPL-3.0，只读思路）

- 真正有价值的是 `.agents/skills/yibiao-user-manual/SKILL.md` 的**流程约束写法**：范围固定（确定范围→生成→服务器比较→确认发布）、明确"不自行增加规划/测试/兜底步骤"、错误时"立即停止并报告原始错误，不自动重试、不换工具"。
- 与本项目关系：可借鉴其"**单一技能只做被选定的任务，不扩散**"的边界写法，用于本项目 SKILL.md 的"何时不用"和失败处理，避免 Agent 自由发挥。

不吸收：Electron 客户端、issue-wiki 发布链路。

### 9. BidMaster-Pro（AGPL-3.0，只读思路）

- `skills/interpret/tender_interpret/SKILL.md`：15 维度解读，关键词取上下文 → 并发 LLM → 聚合 JSON。
- `skills/check/compliance_check/SKILL.md`：提取硬性要求 → 逐条在投标文件找响应 → 输出 `total_requirements / compliant / non_compliant / items`。
- 这两个 SKILL.md 本身**只有流程描述，实现全在平台服务里**——再次印证"平台化技能包"对本项目无参考价值；但其**输出 JSON 字段设计**（逐条 `compliant` 状态）可对齐到我们的 `check_bid --veto` 结果。

不吸收：FastAPI + LangGraph + Redis/Celery + PostgreSQL + Electron 桌面端。

### 10. BidCraft（Apache-2.0）

- `思路/` 七篇：LLM Wiki 而非 RAG、上下文取舍、对话式编制、MinerU 解析、降幻觉、去重。
- README 明确了与评分强相关的模块：**全局事实表（数字单独管理、标出处）**、**评分办法逐项分值结构化**、**废标风险**、**评分项覆盖度检查 + 数字一致性核对**、**目录生成（招标规定优先）**、**标段隔离**、**导出带页码的 Word/PDF**。
- 其 `list_tender_requirements` / `list_facts` / `get_chapter_tree` 工具接口把"结构化要求、事实、目录"作为三个可查询对象。

可吸收（本轮落地）：
1. **评分点任务卡**：把"章节 → 评分点 → 分值 → 得分条件 → 证据"做成生成阶段可直接消费的 JSON，而不是只给人看的报告。
2. **数字一致性**：报价/税率/工期/日期跨章比对（对应其"同一数字不出现三种写法"）。
3. **目录优先级**：招标规定目录优先（本项目模版驱动已具备，需在文档中明确）。
4. **完成核验**：声称生成成功必须有工具产物与回读证据。

不吸收：其 FastAPI + PostgreSQL + 前端三栏工作台。

## 五、吸收 / 拒绝汇总

| 设计 | 来源 | 决定 | 落地方式 |
|---|---|---|---|
| 评估用例带可程序化断言 + pass_rate 聚合 | anthropics/skills | 采用（轻量） | `tests/evals/` + `run_evals.py` |
| description 只写触发、不写流程摘要 | superpowers / openai | 采用 | 改 SKILL.md frontmatter |
| 完成声明必须有新鲜验证证据 | superpowers | 采用 | SKILL.md 增"交付门槛"节 + 脚本回读 |
| 常设 DoD 清单 | addyosmani | 采用（并入现有交付边界） | SKILL.md 第 13 节扩写 |
| Progressive Disclosure / 自由度分级 | openai / anthropics | 已符合，保持 | — |
| 页码 locator + 统一中间表示 | MinerU / Docling | 采用（不引依赖） | `extract.py` 输出 block 级 `{page, type, text}`；`analyze_body` 保留页码 |
| element metadata（页码/类型） | Unstructured | 采用 | 同上 |
| 评分点任务卡接入生成 | BidCraft / BidMaster | 采用 | 新增 `chapter_plan.py`，`generate_from_template` 消费 |
| 逐条合规状态 JSON | BidMaster | 采用 | `check_bid --veto` 输出现状已接近，补"自动生成 veto.json" |
| 数字一致性跨章核对 | BidCraft | 采用 | `check_bid` 增加税率/日期/人员/工期比对 |
| eval-viewer / Web 评审界面 | anthropics | 拒绝 | 与轻量定位冲突 |
| Electron / LangGraph / 向量库 / PG / Redis | FB208 / BidMaster / BidCraft | 拒绝 | 平台化 |
| MinerU/Docling/Unstructured 作为运行时依赖 | 三者 | 拒绝 | 体量与模型成本过高 |
| 多 runtime 插件打包 | superpowers | 拒绝 | 本环境单一 Agent |
| UI 元数据（openai.yaml） | openai | 拒绝 | 本环境不需要 |
