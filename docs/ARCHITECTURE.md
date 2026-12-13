# 架构说明

## 一、定位

本项目是一个**轻量、可移植的 Agent Skill**：知识放在 `references/`，能力放在 `scripts/`，流程编排放在 `SKILL.md`。不引入服务端、数据库、消息队列、向量库或前端。

```text
biddocument/
├── .skills/bid-writing-suite/     # 唯一技能（canonical）
│   ├── SKILL.md                   # 渐进式加载入口：流程、硬规则、导航
│   ├── scripts/                   # 可执行工具（20 个，标准库优先）
│   ├── references/                # 专业方法与规则（14 份）
│   └── examples/                  # 合成示例数据
├── docs/                          # 架构/使用/竞品/审计/安全/协议/报告
├── tests/                         # 合成测试与端到端样例
├── tools/check_git_safety.py      # 企业数据泄漏检查
└── data_workspace/                # 运行工作区（企业数据与产出不入库）
```

## 二、数据流

```text
招标文件(docx/xlsx/pdf) ──extract──► 结构化块(JSON, 含表格/段落)
                                      │
                              analyze_body / analyze_format
                                      ▼
                  正文分析(条款/否决/参数/评分，含页码证据) + 标书写作要求模版
                                      │
                     scoring_matrix ──┴──► 评分矩阵(评分点→分值→章节)
                                      │
                     advantage_report ─────► 竞争优势(证据/缺口)
                          ▲ enterprise_index ─┘（只读资料索引）
                                      │
                     chapter_plan ─────────► 章节任务卡(逐章评分点/证据/缺口)
                                      │
        企业资料(enterprise_credit_data) ─enterprise_data──► 可信字段
                                      ▼
                     generate_from_template（模版驱动，--plan 消费任务卡）
                        或 generate_bid（原格式保真）
                                      ▼
                逐章 md（按评分点分节）+ 00_取材清单.json + 00_生成清单.md
                                      ▼
                     render_docx（目录域/页眉/页码 + 保存后回读）──► 商务标书.docx / 技术标书.docx
                                      ▼
                     check_bid（评分覆盖/废标分级/跨章一致性）/ verify_docx / evaluate_bid
                                      ▼
                            检查报告 + 校验报告 + 缺项清单 + 交付稿
```

## 三、模块职责

| 模块 | 职责 | 边界 |
|---|---|---|
| `extract.py` | 多格式 → 统一块结构（含表格、页码） | 不做业务判断 |
| `analyze_body.py` | 条款/否决/技术参数/评分表抽取 | 不做章节规划 |
| `analyze_format.py` | 响应格式 → 章节与槽位 | 不填值 |
| `scoring_matrix.py` | 评分点结构化、分值与覆盖校验、章节映射 | 不生成正文 |
| `chapter_plan.py` | 评分点按章聚合成任务卡 | 不判定得分 |
| `advantage_report.py` | 企业优势提炼与缺口识别 | 只引用真实资料 |
| `enterprise_index.py` | 企业资料目录索引（只读标签） | 不读正文/不复制 |
| `enterprise_data.py` | 企业资信加载、字段映射、冲突记录 | 不外传数据 |
| `veto_from_analysis.py` | 否决条款分类/关键词/证据桥接 | 不做合规判定 |
| `verify_docx.py` | 最终 DOCX 回读校验 | 不改内容 |
| `generate_from_template.py` | 模版驱动逐章生成、资信回填、取材清单 | 不排版 |
| `render_docx.py` | 逐章 md → docx | 不改内容 |
| `generate_bid.py` | 原格式保真生成 | 不替换原格式 |
| `gap_report.py` | 缺项清单与双向校验 | 不做补齐 |
| `check_bid.py` | 生成后自检、评分覆盖、废标分级 | 不做语义改写 |
| `evaluate_bid.py` | 结构化评分 | 不评价合规 |
| `finalize_navigation.py` | 目录页码定稿 | 依赖渲染 PDF |

## 四、扩展方式

| 要新增的内容 | 放哪里 | 是否需要改核心流程 |
|---|---|---|
| 新行业写作方法 | `references/` 新增一份方法文件 | 否 |
| 新采购类型框架 | `scripts/type_frameworks.py` 增一条规则 | 否 |
| 新文档格式解析 | `scripts/extract.py` 增加一个格式分支 | 否 |
| 新输出模板 | `references/chapter-templates.md` 或 `examples/` | 否 |
| 新质量检查规则 | `check_bid.py` 增加一个独立检查函数 | 是（局部） |
| 新评分维度 | `advantage_report.py` 的 `DIMENSIONS` 增加条目 | 否 |

原则：**新增知识不写进 SKILL.md，新增能力不写成一个服务**。

## 五、质量与安全

- 质量：每个脚本可独立运行、有确定退出码；`tests/` 18 个用例覆盖解析、矩阵、任务卡、生成、DOCX、veto、索引、安全；`tests/evals/run_evals.py` 跑 10 个业务场景并输出量化通过率（缺依赖的场景如实跳过，不伪造）。
- 数据：企业资料只在本地读取；`tools/check_git_safety.py` 在提交与推送前拦截企业数据、凭据与生成产物。
- 可追溯：评分点记录原文与页码；生成结果输出 `00_取材清单.json`，逐章记录资信来源与占位。

## 六、依赖策略

默认依赖：`python-docx`、`openpyxl`、`pypdf`、`PyYAML`、`PyMuPDF`。
可选：OCR（PaddleOCR 系），未安装时扫描件解析降级为 `needs_ocr`。

新增依赖的准入：能复用现有依赖就不新增；必须新增时说明必要性、体积、许可证与替代方案。评分矩阵、优势分析、安全检查、测试全部使用标准库。

## 九、第三轮扩展：资料索引与证据状态

```text
企业资料目录（只读）
   └─ enterprise_index.py ──► 企业资料索引.json（分类/指纹/有效期/增量/冲突）
                                      │
评分矩阵 ──► evidence_store.py ───────┴──► 评分矩阵_含证据.json
                                      │      （VERIFIED/PENDING/MISSING/EXPIRED/CONFLICT/NOT_REQUIRED）
                                      ├─► advantage_report（优势/缺口）
                                      └─► chapter_plan（任务卡带证据状态）
                                                 │
                                         generate --plan（按评分点分节）
                                                 │
                              check_bid（过期/冲突阻断 + 待核验提示）
```

设计约束：

1. 索引与证据都写在**私有目录或临时目录**，不进入仓库；
2. 证据判断是确定性的（路径/文件名/指纹/有效期），语义判断仍交给模型与人工；
3. 新增资料类别只需扩展 `CATEGORY_RULES` 与 `MATCH_RULES`，不动主流程；
4. 不引入数据库、不引入向量检索；索引为单个 JSON，可增量刷新。

## 十、合成演示数据

`demo/synthetic/` 是独立于真实数据的演示与回归集：虚构企业、虚构招标、虚构评分与模版。它同时承担两个作用：

- 比赛/演示：不暴露客户信息；
- 回归：`tests/test_evidence.py` 校验其合成标记与索引行为。
