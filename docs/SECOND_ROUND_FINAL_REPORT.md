# 第二轮最终交付报告

- 报告日期：2026-12-13
- 仓库：`/home/user/Dev/Projects/pyproject/biddocument`，分支 `develop`
- 第二轮起止：`f8ed4fb`（第一轮末）→ 本轮 3 个提交
- 定位：**保持轻量 Agent Skill**，未引入服务端、数据库、队列、向量库、前端

## 一、第一轮成果审计

见 `docs/SECOND_ROUND_AUDIT.md`。结论：第一轮真实完成的部分（技能收敛、评分矩阵、优势分析、取材清单、废标分级、安全治理、10 个测试）保留；同时用代码证据纠正了 3 项"报告写完成但流程未闭环"：

| 第一轮表述 | 代码证据 | 第二轮处理 |
|---|---|---|
| 评分矩阵已建 | 生成脚本对 `scoring` 零引用 | 新增任务卡并接入 `--plan` |
| 证据链可追溯 | `analyze_body` 丢页码，`scoring.evidence` 靠人工 | `all_text` 带页码，新增 `否决条款证据` |
| Word 输出通过检查 | 检查对象是 md/模版，非最终 docx | `render_docx` 回读 + `verify_docx.py` |

## 二、最新项目架构

```text
SKILL.md（234→259 行，description 只写触发）
  ├─ ① 解析  extract / analyze_body / analyze_format / run_analyze
  ├─ ② 口径  references/tender-types.md
  ├─ ③ 得分  scoring_matrix → chapter_plan → advantage_report（+enterprise_index）
  ├─ ④ 数据  enterprise_data / make_form / run_generate
  ├─ ⑤ 生成  generate_from_template（--plan）/ generate_bid / render_docx
  └─ ⑥ 质检  check_bid（评分覆盖/废标分级/跨章一致性）/ verify_docx / evaluate_bid / finalize
scripts 19 个核心脚本（新增 4：chapter_plan / enterprise_index / veto_from_analysis / verify_docx）
references 14 份；tests 18 用例；tests/evals 10 场景；docs 10 份
```

无新增运行时依赖（新脚本全部标准库 + 既有 python-docx）。

## 三、竞品研究清单（2026-12-13 查询）

见 `docs/SECOND_ROUND_COMPETITOR_ANALYSIS.md`。

| 项目 | Star | 许可证 | 实际研究内容 |
|---|---|---|---|
| anthropics/skills | 207,584 | 各 skill 内 LICENSE.txt | skill-creator 全文、eval 断言/聚合脚本、schemas、grader |
| obra/superpowers | 337,032 | MIT | writing-skills、verification-before-completion |
| addyosmani/agent-skills | 124,446 | MIT | definition-of-done、orchestration-patterns、commands |
| openai/skills | 29,532 | 无 license 字段 | skill-creator 全文（Progressive Disclosure / 自由度） |
| opendatalab/MinerU | 85,140 | NOASSERTION（AGPL 系） | CLI 契约、页码 locator、分级质量档 |
| docling-project/docling | 71,909 | MIT | DoclingDocument、chunking、backend→pipeline→datamodel |
| Unstructured-IO/unstructured | 15,853 | Apache-2.0 | partition 全格式、chunking/title、element metadata |
| FB208/OpenBidKit_Yibiao | 3,473 | AGPL-3.0 | 用户手册 Skill 的流程约束写法 |
| guangshu100/BidMaster-Pro | 506 | AGPL-3.0 | compliance_check / tender_interpret 的 JSON 字段设计 |
| zeronezer/bidcraft | 57 | Apache-2.0 | 七篇设计文章：事实表、评分结构化、去重、降幻觉 |

克隆方式：`--depth 1 --single-branch --filter=blob:none` 到 `/tmp/biddocument_second_round_research/`，未复制任何源码进仓库。

## 四、发现并修复的问题

| # | 问题（证据） | 修复 | 测试 |
|---|---|---|---|
| 1 | 评分矩阵不参与生成（grep 零引用） | `chapter_plan.py` + `generate_from_template --plan`：narrative 章按评分点分节 | `test_generation_consumes_plan`、eval-01 |
| 2 | 否决条款/评分点无页码证据 | `analyze_body.all_text` 带页码；新增 `否决条款证据`；`veto_from_analysis` 落证据 | eval-04、`test_generates_veto_json` |
| 3 | 否决条款→veto.json 需人工转换 | 新增 `veto_from_analysis.py`（分类/严重度/关键词/页码） | `test_classify_and_keywords` |
| 4 | 报价检查重复告警 | 删除重复块 | 现有 e2e |
| 5 | 只查报价一致性 | 增税率/工期/签署日期跨章比对，入 `consistency` 报告 | e2e 报告字段 |
| 6 | 条件章硬编码 `ch02a/ch03/ch07f`，换模版会误删正文章节 | `should_skip()` 按标题语义判定；生成与质检共用 | `test_skip_by_title_not_hardcoded_id` |
| 7 | 正文章节标题重复输出 | 去掉 `render_narrative/render_attachment` 内的重复标题 | 生成物检查 |
| 8 | DOCX 无目录/页眉/页码，生成后不回读 | `render_docx` 加 TOC/页眉/页脚 PAGE 域 + 保存后回读；新增 `verify_docx.py` | `test_render_has_toc_footer_and_reopens`、eval-10 |
| 9 | 企业资料需人工逐个说明 | `enterprise_index.py` 只读索引 + 同名冲突；`advantage_report --profile` | `test_index_classifies_without_copying` |
| 9b | **真实企业资料读取为 0**：实际 catalog 在 `_catalog/` 子目录，显式目录只查根级 | `enterprise_data.discover_candidates` 增加有限深度发现；实测读到 9 个字段 / 106 项资质 / 1 个来源 | `test_nested_catalog_discovery` |
| 10 | 优势表述模板化 | 按维度措辞 + 条数 + "可逐项核对" | `test_advantages_have_evidence_and_gap_detected` |
| 11 | 无评估体系 | `tests/evals/run_evals.py`：10 场景、确定性断言、自动通过率 | 8 通过 / 1 跳过 / 1 人工 |
| 12 | description 含流程摘要 | 改为纯触发描述 | `self_test` frontmatter 校验 |

## 五、采用与拒绝的竞品设计

采用：评估断言与 pass_rate 聚合（anthropics）、description 只写触发 + 完成声明要有新鲜证据（superpowers/openai）、常设交付门（addyosmani）、页码 locator 与统一中间表示（MinerU/Docling）、element metadata（Unstructured）、评分点任务卡与数字一致性（BidCraft/BidMaster）。

拒绝：eval-viewer 与 Web 评审、Electron/FastAPI/LangGraph/向量库/PG/Redis、MinerU/Docling/Unstructured 运行时依赖、多 runtime 插件打包、`openai.yaml` UI 元数据。理由均是"与轻量 Skill 定位冲突或依赖过重"。

## 六、修改文件清单

**新增**：`docs/SECOND_ROUND_AUDIT.md`、`docs/SECOND_ROUND_COMPETITOR_ANALYSIS.md`、`docs/SECOND_ROUND_FINAL_REPORT.md`、`scripts/chapter_plan.py`、`scripts/enterprise_index.py`、`scripts/veto_from_analysis.py`、`scripts/verify_docx.py`、`tests/test_round2.py`、`tests/evals/run_evals.py`。

**修改**：`SKILL.md`、`scripts/{analyze_body,advantage_report,check_bid,generate_from_template,render_docx,run_generate,self_test}.py`、`references/{scoring-strategy,competitive-advantage}.md`、`README.md`、`CHANGELOG.md`、`docs/{ARCHITECTURE,USAGE}.md`、`.gitignore`。

## 七、新增功能与复杂度

| 功能 | 复杂度 | 说明 |
|---|---|---|
| 章节任务卡 | 低（1 脚本，纯标准库） | 只做聚合，不改数据模型 |
| veto 桥接 | 低 | 确定性分类，不调模型 |
| 企业资料索引 | 低 | 只读文件名，不建库 |
| DOCX 回读 | 中 | 用 python-docx 现有依赖，无新依赖 |
| 评估运行器 | 中 | 单文件 + JSON 报告，无平台 |

架构复杂度：脚本 22→26（含 4 个新脚本），SKILL.md +25 行；无新服务、无新依赖、无数据库。

## 八、测试结果（本次实际运行）

```text
python tests/run_tests.py        → Ran 18 tests, OK (skipped=1，原因 pypdf 未安装)
python tests/evals/run_evals.py  → 10 场景：通过 8 / 失败 0 / 跳过 1 / 人工 1
python .skills/.../self_test.py  → ok: true, core_scripts: 19
python tools/check_git_safety.py → 企业数据安全检查通过（退出码 0）
```

跳过项与人工项均如实标注，未计入通过率。

## 九、第一轮与第二轮对比（仅列可核验项）

| 指标 | 第一轮 | 第二轮 |
|---|---|---|
| 评分矩阵是否进入生成物 | 否 | 是（narrative 章按评分点分节） |
| 否决条款页码证据 | 无 | 有（`否决条款证据`） |
| veto.json 生成方式 | 人工 | 脚本桥接 + 人工复核 |
| 最终 DOCX 回读 | 无 | `verify_docx.py`（标题/表格/页脚 PAGE 域） |
| 单元用例 | 10 | 18 |
| 业务评估场景 | 0（仅问答式 evals.json） | 10（8 自动 + 1 跳过 + 1 人工） |
| 条件章判定 | 硬编码 id | 标题语义 |

未做"第一轮 vs 第二轮同输入跑分"：第一轮没有可运行的评估基线，**不伪造对比数据**；上表只比较代码与测试的可核验差异。

## 十、企业数据安全检查

- 原始数据：`/home/user/Dev/Projects/pyproject/enterprise_credit_data` 只读使用，未修改、未复制进仓库、未提交生成结果。
- `git ls-files`：无企业资料；`tools/check_git_safety.py` 退出码 0；pre-commit/pre-push 钩子生效（提交日志可见检查输出）。
- `.gitignore`：企业目录、生成产物、凭据、缓存、评估报告均已排除。
- **历史风险仍在**：GitHub 公开仓库 `b8cc410` 起的历史包含企业数据，**本轮未推送 GitHub、未重写历史**，风险与处置建议同第一轮。

## 十一、Git 与远端

| 项 | 状态 |
|---|---|
| 本轮提交 | `8b62602` docs 审计与研究；`0ea3ad0` feat 技能链路；`f6e63c5` test/evals 与文档；`e4aff5a` 企业资料嵌套发现修复与报告 |
| 组织 Gitee `upstream/develop` | `e4aff5a`（已推送） |
| 个人 Gitee `gitee/develop` | `e4aff5a`（已推送） |
| 个人 GitHub `github/develop` | `2967a96`，**暂停**（public + 历史含企业数据） |
| force push / 历史重写 | 未执行 |

## 十二、尚未解决与下一轮建议

1. **GitHub 可见性**：需转 private 或授权清理历史后再推送；在此之前 GitHub 保持落后。
2. **OCR**：`pypdf`/PyMuPDF/PaddleOCR 未安装，扫描件场景 skip；安装后可补 eval-07。
3. **评分点自动提取准确率**：仍以正则兜底，推荐用模型/人工整理 `评分标准.json`；矩阵会校验总分兜底。
4. **写作质量**：竞争力/语言质量未量化，保留人工评审（eval-09）。
5. **目录页码定稿**：`finalize_navigation.py` 依赖 PyMuPDF，当前用 TOC 域 + Word 更新域替代。
6. 下一轮可做：把 `chapter_plan` 的"优势→评分点"映射细化到段落级；为评分点提取加入表格结构化优先级；补 OCR 场景。
