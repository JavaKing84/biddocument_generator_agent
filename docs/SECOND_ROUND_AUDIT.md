# 第二轮项目审计（基于代码与测试证据）

- 审计日期：2026-12-13
- 审计对象：`/home/user/Dev/Projects/pyproject/biddocument`，分支 `develop`，HEAD `f8ed4fb`
- 审计原则：**不采信第一轮报告的自述结论**，逐项回看代码、测试与运行结果；凡未见代码/测试证据的，一律不标"已完成"。
- 运行证据：
  - `python3 tests/run_tests.py` → `Ran 10 tests ... OK (skipped=1)`（skip 原因：`pypdf` 未安装）
  - `python3 .skills/bid-writing-suite/scripts/self_test.py` → `ok: true`，13 个核心脚本就位
  - `python3 tools/check_git_safety.py` → `企业数据安全检查通过`，退出码 0

## 一、结论摘要

第一轮**确有真实成果**：技能已收敛为单一 `bid-writing-suite`，评分矩阵、优势分析、取材清单、废标分级四个新能力有代码、有测试；企业数据已从索引移除，安全检查脚本可用。但存在三类真实缺口：

1. **评分矩阵没有真正接入生成流程**——它只产出报告，生成脚本对评分矩阵零引用（`grep -n "scoring\|优势" scripts/generate_from_template.py scripts/run_generate.py scripts/render_docx.py` 无结果）。即"评分点全覆盖"目前靠人看报告，不靠流程。
2. **证据链断在解析层**——PDF 的页号在 `extract.py` 里保留（`extract.py:187` 写入 `pages[].i`），但 `analyze_body.py` 的 `find_veto()`（`analyze_body.py:110-120`）只返回句子、丢掉页码；评分点 `evidence` 字段靠人工填。
3. **Word 交付不完整**——`render_docx.py` 只做标题/段落/表格装配，无目录域、页码、页眉页脚（全文 119 行，无 `add_field`/`footer`/`header` 相关逻辑）；生成后也未自动回读 docx 校验，`check_bid.py` 只查 `.md`。

另有 1 个真实代码缺陷：`check_bid.py` 报价数值检查重复执行（`check_bid.py:121-128` 与 `check_bid.py:189-190`），同一 warn 输出两次。

## 二、逐项审计（五档标注）

标注口径：**A 已完成且质量良好 / B 已完成但存在不足 / C 部分完成 / D 尚未实现 / E 不值得引入**。

| # | 模块 | 档 | 证据 | 真实问题 |
|---|---|---|---|---|
| 1 | SKILL.md 结构与触发 | B | SKILL.md 234 行；frontmatter 仅 `name`+`description`（`SKILL.md:1-4`）；六阶段流水线 + 导航表 | description 仍混入流程摘要；阶段③的"必做"在流程上没有强制点，属"文档要求"而非"流程约束" |
| 2 | 技能收敛 | A | `.skills/` 仅剩 `bid-writing-suite`；`.skills/README.md` 说明历史 | 无 |
| 3 | references 组织 | A | 14 份 md，最长 208 行；按阶段在 SKILL.md 导航表引用 | 无 |
| 4 | scripts 职责与依赖 | A | 22 个脚本；评分/优势/校验为纯标准库；统一入口 `bid_suite.py` | `generate_bid.py` 2369 行偏大，但为成熟代码，不动 |
| 5 | 企业资料读取 | B | `enterprise_data.py:163-200` catalog/facts 双源、`conflicts` 记录、只回填 `status=confirmed`（`:116`） | 只做"字段级"读取；不扫目录、不建文件索引，用户仍需手工给 `facts.json`，与"放入资料即可理解"的定位有距离 |
| 6 | 企业资料冲突处理 | A | `enterprise_data.py:9` 冲突以 catalog 为准并记录待核对，不静默覆盖 | 无 |
| 7 | 招标文件解析（docx/xlsx/PDF） | B | `extract.py:174-192` 文本层 PDF + 页号；`analyze_body.py` 提取否决/参数/评分表 | 扫描件需 OCR（可选依赖未装）；解析结果没有页码字段 |
| 8 | 解析证据链（页码/行号） | C | `extract.py:187` 有页号，`analyze_body.py:110-120` 丢页号；`scoring_matrix.py:23` 有 `evidence` 字段但无自动填充 | 评分点"招标原文+页码"目前只能人工补 |
| 9 | 评分矩阵 | B | `scoring_matrix.py`（363 行）：总分校验 `:255`、未落章阻断 `:357`、分类→章节映射 `:207-234` | 生成阶段零引用；`extract_from_analysis` 正则兜底（`:45`）易多提/漏提，无"表格行结构化"优先级 |
| 10 | 评分矩阵接入生成 | D | 生成脚本对 `scoring`/`优势` 零引用（grep 证据见摘要） | **本轮最核心要补的能力** |
| 11 | 竞争优势分析 | B | `advantage_report.py` 七维度（`:26-34`）、证据路径、缺口；但 `template_statement()`（`:144-154`）按字段名拼句，产出偏模板化 | 依赖 facts 的**字段名**，不读文件索引与正文；未参与章节写作 |
| 12 | 章节规划 | B | 模版章节 + `type_frameworks.py` 类型框架；评分点→章节映射在矩阵侧 | 映射结果不回写模版，生成时不知道哪章承载哪些评分点 |
| 13 | 章节内容生成 | B | `generate_from_template.py` 逐章 md + 条件章 + 资信回填 + `00_取材清单.json` | 不消费评分矩阵/优势报告；无"评分点响应段落"结构 |
| 14 | 缺失资料识别 | B | `advantage_report.py:126-131` 缺口→【待补】；`check_bid.py:129` 汇总待补 | 缺失判断基于 facts 字段名，而非"评分点需要的证明材料是否在企业目录中存在" |
| 15 | 废标风险检查 | B | `check_bid.py:154-187` invalidBid/rejectionItem 分类 + `risk_level`；`analyze_body.py:110` 抽否决句 | 否决条款→veto.json 需人工转换；关键词命中法会漏"同义改写"；无"资格条件逐条比对" |
| 16 | 全文一致性检查 | C | `check_bid.py:121-128` 报价数值、残留槽位、verbatim 抽查 | 只查报价数值；日期/人员/税率/技术参数未做跨章比对；且有重复 warn 缺陷 |
| 17 | Word 生成 | C | `render_docx.py` 119 行：标题/段落/表格/分页 | 无目录域、页码、页眉页脚；`finalize_navigation.py` 依赖 PyMuPDF（未装）；生成后无 docx 回读校验 |
| 18 | Word 回读验证 | D | `check_output.py:3` 校验的是"写作要求模版 json/md"，不是最终 docx | 验收要求"重新读取最终文件"目前无实现 |
| 19 | 单元/集成测试 | B | `tests/` 10 用例：解析、矩阵、优势、端到端、Git 安全，全部合成数据 | 无评估场景集、无量化指标；PDF 用例 skip |
| 20 | Skill 评估体系 | C | `evals/evals.json` 104 行，5 个问答式 eval（人工判分） | 无量化指标、无运行器、无基线对比 |
| 21 | Git 安全 | A | `.gitignore` 覆盖企业目录/产物/凭据；`tools/check_git_safety.py` 退出码 0；`git ls-files` 无企业资料 | 钩子仅本地安装，不随仓库分发（已在文档说明） |
| 22 | 双仓库同步 | C | `develop` = `upstream/develop` = `gitee/develop` = `f8ed4fb` | `github/develop` 停在 `2967a96`；GitHub 为 public 且历史含企业数据，按安全策略暂停 |
| 23 | 文档完整性 | A | README 中英、ARCHITECTURE/USAGE/SECURITY_AUDIT/UNATTENDED_PROTOCOL/CHANGELOG 齐备 | 无 |
| 24 | 平台化倾向 | E | — | 竞品中的 Electron/LangGraph/向量库/多租户一律不引入 |

## 三、第一轮报告与实际的差异（纠偏）

| 第一轮报告表述 | 实际证据 | 修正 |
|---|---|---|
| "评分矩阵：评分项→章节映射，覆盖率统计" | 功能存在，但仅生成报告 | 标为 B，本轮补"接入生成" |
| "取材清单：逐章来源追溯" | `generate_from_template.py` 确有 `00_取材清单.json` | 保留 A，但清单粒度是槽位，不含评分点 |
| "测试：10 个用例" | 属实，1 个 skip | 保留，补评估场景 |
| "Word 输出通过检查" | 检查对象是 md/模版，不是 docx | 降为 C/D，本轮补 docx 回读 |
| "新增加速度…" 等无 | — | — |

## 四、本轮要修的真实问题（按优先级）

| 优先级 | 问题 | 证据 | 方案（轻量） |
|---|---|---|---|
| P0 | 评分矩阵未接入生成 | grep 零引用 | 生成前生成"章节→评分点"任务卡，写入逐章 md 的响应要求；生成后由 `check_bid` 校验每章是否覆盖其评分点 |
| P0 | 证据链断在解析 | `analyze_body.py:110` | 否决/参数/评分抽取时保留来源文件与页码；评分矩阵自动填 `evidence` |
| P0 | Word 无目录/页码/页眉页脚 | `render_docx.py` 全文 | 在 render 中加 TOC 域、页码页脚、页眉；生成后回读 docx 校验章节数/表格数 |
| P1 | 优势报告模板化、不读目录 | `advantage_report.py:144` | 支持 `--profile` 文件索引 + 从 facts 取值成句；输出"可写句 + 证据"而非统一句式 |
| P1 | 一致性只查报价 | `check_bid.py:121` | 增加税率/交货期/日期/人员三类跨章比对 |
| P1 | 废标条款需人工转 json | 无桥接脚本 | 新增 `veto_from_analysis.py`：正文分析→veto.json（分类+严重度），人工复核 |
| P1 | 重复 warn 缺陷 | `check_bid.py:121-128` 与 `:189-190` | 删除重复块 |
| P2 | 企业资料不自动索引 | `enterprise_data.py` 只读 facts | 新增 `enterprise_index.py`：扫目录→分类→索引 JSON（只读，不入库） |
| P2 | 评估无量化指标 | `evals/evals.json` | `tests/evals/` 10 场景 + `run_evals.py` 量化指标 |
| P2 | GitHub 公开仓库历史泄露 | 远端核对 | 保持暂停，报告 |

## 五、不值得引入（记录即止）

- Electron 客户端、FastAPI/LangGraph 编排、向量库、PostgreSQL、Redis/Celery：与"轻量 Skill"定位冲突。
- MinerU/Docling/Unstructured 作为运行时依赖：体积与模型下载成本过高；只吸收"统一文档表示 + 页码/表格结构"的设计，解析仍走现有 `extract.py` + 可选 OCR。
- 多 Agent 分工与插件注册中心：单 Skill + 脚本即可完成全流程。
