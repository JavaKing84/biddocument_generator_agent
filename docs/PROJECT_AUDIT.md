# 项目现状审计

- 审计日期：2026-12-13
- 审计对象：`/home/user/Dev/Projects/pyproject/biddocument`（分支 `develop`，基线提交 `bc8f71c` + 安全提交 `eaec0e8`）
- 审计方式：逐文件阅读 `SKILL.md`、`scripts/*.py`（18 个）、`references/*.md`（约 40 份）、`examples/`、`evals/`；核对 CLI 与函数边界；运行 `self_test.py` 观察现状。

## 一、总体判断

这是**一个已经成型的技能包**，不是空壳：五阶段流水线、18 个脚本、40 余份参考资料齐备，`bid-writing-suite` 是整合后的主力技能。主要问题不是"功能缺失"，而是：

1. **技能重复**：5 个技能并存，`references/` 大量重复，维护成本高，Agent 触发时容易选错。
2. **业务核心缺口**：没有结构化的"评分矩阵"，没有独立的"竞争优势分析"步骤，评分点与章节之间没有显式映射。
3. **证据链不完整**：解析结果没有页码/行号证据字段，生成结果没有章节级取材清单。
4. **合规检查未分类**：只有一致性自检 + 避坑清单，缺"废标项分类 + 风险等级 + 确定性规则"。
5. **测试与文档缺失**：只有 `self_test.py`，没有 `tests/`、没有合成端到端样例；README 是占位模板。

## 二、逐项审计

| # | 审计项 | 现状 | 结论 |
|---|---|---|---|
| 1 | SKILL.md | `bid-writing-suite/SKILL.md` 199 行，五阶段清晰、导航表完整、失败降级表完整；frontmatter 含非标准 `whenToUse`，description 过长且含流程摘要 | 已实现且质量良好，需按规范微调 |
| 2 | 子技能 | 5 个：`bid-writing-suite`（整合版，canonical）、`skills_a`（一次性项目生成器，硬编码本项目）、`bid-writing-guide`、`bid-document-generator`、`bid-response-format-parser`；后四者内容已并入 suite | 冗余，需收敛 |
| 3 | Prompt / 写作方法 | `references/chapter-writing.md`、`chapter-templates.md`、`writing-requirements-schema.md`、`format-spec.md` 质量高，规则可判定 | 已实现且质量良好 |
| 4 | Python 工具 | 18 个脚本，优先纯标准库，职责清晰，CLI 统一；`bid_suite.py` 提供统一入口 | 已实现且质量良好 |
| 5 | 文档解析 | `extract.py` 支持 docx/xlsx/文字 PDF，OCR 可选并降级标 `needs_ocr`；docx 畸形结构容错 | 已实现，缺证据字段 |
| 6 | 企业数据读取 | `enterprise_data.py`：catalog/facts 双源、只回填 confirmed、冲突以 catalog 为准并记待核对、动态项保持缺项 | 已实现且质量良好，缺索引与按评分项检索 |
| 7 | 评分细则处理 | `analyze_body.py` 抽取评分办法文本，未产出结构化评分矩阵，无覆盖率与分值合计校验 | **部分实现（核心缺口）** |
| 8 | 章节规划 | 模版驱动章节 + `type_frameworks.py` 类型框架（工程/货物/服务） | 已实现，缺评分项→章节映射 |
| 9 | 内容生成 | `generate_from_template.py` 逐章 md + 槽位回填 + 条件章；`generate_bid.py` 原格式保真 | 已实现且质量良好，缺取材清单 |
| 10 | Word 生成 | `render_docx.py` 装配两册；`finalize_navigation.py` 目录页码定稿；`check_output.py` 回读校验 | 已实现且质量良好 |
| 11 | 合规检查 | `check_bid.py` 四类自检（残留槽位/章节齐全/verbatim 未改写/待补汇总）+ `rejection-pitfalls.md` 清单 | 部分实现，缺分类与风险等级 |
| 12 | 质量复核 | `evaluate_bid.py` 结构化评分；`self_test.py` 虚构样例自检 | 已实现 |
| 13 | 测试 | 仅 `self_test.py`（脚本级自检），无 `tests/`、无 pytest、无端到端合成样例、无 CI | **尚未成体系** |
| 14 | 文档 | 根 `README.md` 为 Gitee 模板占位；`.skills/README.md` 只列 2 个技能（已过时）；无 `docs/` | **缺失** |

## 三、代码与技能清单

### 技能目录

| 技能 | SKILL.md 行数 | 脚本 | 参考资料 | 判断 |
|---|---|---|---|---|
| `bid-writing-suite` | 199 | 18 | 12 | **保留为 canonical** |
| `skills_a` | 102 | 8 | 14 | 与 suite 重复；一次性项目脚本已脱敏；**归档为 legacy** |
| `bid-writing-guide` | 93 | 0 | 4 | 已被 suite 吸收，**归档** |
| `bid-document-generator` | 155 | 3 | 7 | 已被 suite 吸收，**归档** |
| `bid-response-format-parser` | 227 | 2 | 2 | 已被 suite 吸收，**归档** |

### suite 脚本职责

| 脚本 | 职责 | 依赖 |
|---|---|---|
| `extract.py` | docx/xlsx/pdf → md + 结构化 JSON | python-docx / openpyxl / pypdf（可选） |
| `analyze_body.py` | 正文事实抽取（条款/否决/参数/评分） | 标准库 |
| `analyze_format.py` | 响应格式解析（章节/槽位） | 标准库 |
| `run_analyze.py` | 分析编排 | 标准库 |
| `check_output.py` | 写作要求模版自检 | 标准库 |
| `make_form.py` | 缺失项填写 HTML/Word | 标准库 |
| `generate_from_template.py` | 模版驱动逐章生成 | 标准库 |
| `render_docx.py` | 逐章 md → docx | python-docx |
| `check_bid.py` | 生成后一致性自检 | 标准库 |
| `type_frameworks.py` | 工程/货物/服务框架注入 | 标准库 |
| `collect_info.py` | 静态待填清单 | 标准库 |
| `generate_bid.py` | 原格式保真生成 + 企业事实回填 | python-docx / PyYAML |
| `enterprise_data.py` | 企业数据加载与标签映射 | 标准库 |
| `gap_report.py` | 三列缺项清单 + 双向校验 | python-docx |
| `evaluate_bid.py` | 结构化评分 | python-docx |
| `finalize_navigation.py` | 目录页码定稿 | PyMuPDF |
| `bid_suite.py` | 统一命令入口 | 标准库 |
| `self_test.py` | 虚构样例自检 | 标准库 |

## 四、不适合当前 Skill 定位的部分

1. `skills_a/scripts/build_bid_two_volumes.py`、`build_fill_guide.py`：本质是"某一次投标"的生成脚本，PROJECT 配置硬编码单个项目。已脱敏，但仍不是通用能力 → 作为"骨架示例"保留在 legacy，正式能力由 suite 的模版驱动路径承担。
2. `skills_a/SKILL.md` 中的 Windows 绝对路径、个人记忆路径（`c:\Users\...\.trae-cn\memory\...`）→ 不属于技能内容，归档时删除。
3. `references/` 中重复文件（`chapter-templates.md`、`chapter-writing.md`、`format-spec.md`、`rejection-pitfalls.md` 在 3 个技能里各有一份）→ 只保留 suite 版本。

## 五、真实缺口（本次要补的）

| 缺口 | 影响 | 方案 |
|---|---|---|
| 无结构化评分矩阵 | 无法保证"评分点全覆盖"，容易漏项 | 新增 `scripts/scoring_matrix.py`：从正文分析/写作模版生成评分矩阵，输出覆盖率与分值合计校验 |
| 无竞争优势分析 | 只满足要求，不突出真实优势 | 新增 `references/competitive-advantage.md` + `scripts/advantage_report.py`：从企业事实中提炼可用优势，缺证据标待补 |
| 无评分项→章节映射 | 章节写了但不一定对应得分点 | `scoring_matrix.py` 输出 `chapter` 映射字段，`check_bid.py` 校验覆盖 |
| 无章节级取材清单 | 无法追溯"这句话来自哪份材料" | `generate_from_template.py` 输出 `取材清单.json` |
| 解析无页码证据 | 评分点无法回溯原文 | `extract.py`/`analyze_body.py` 增加 `evidence` 字段（文件/页/段号/行号） |
| 合规检查未分类 | 废标风险无法分级 | `check_bid.py` 输出 `invalid_bid` / `rejection_item` 分类与 `risk_level` |
| 无测试体系 | 改动无回归保障 | 新增 `tests/`：单元 + 端到端合成样例 + Git 安全测试 |
| 文档缺失 | 用户不会用、协作者无法接手 | 补齐 README/ARCHITECTURE/USAGE/UNATTENDED/CHANGELOG |

## 六、依赖评估

现状依赖：`python-docx`、`openpyxl`、`pypdf`、`PyYAML`、`PyMuPDF`（均为成熟、体积可控）；OCR（PaddleOCR）为可选注释。

结论：**不新增任何运行时依赖**。评分矩阵、优势分析、取材清单、安全检查全部用标准库实现；测试用标准库 `unittest` 或已安装的 pytest，不引入新框架。
