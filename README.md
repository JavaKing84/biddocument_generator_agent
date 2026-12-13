# BidDocument Generator Agent

**投标书自动识别与生成智能体**：把一套「招标/采购文件 + 企业真实资料 + 项目决策值」变成可交付审核的 **商务标书 + 技术标书 + 缺失项与填写指引**。

本仓库是一个 **AI Agent Skill**（`SKILL.md` + `scripts/` + `references/` + `examples/`），不是 SaaS 平台，不依赖数据库、消息队列或前端服务。

## 项目简介

覆盖从「读招标文件」到「交付两册标书」的全流程：

- **多格式解析**：docx / xlsx / 文字 PDF / 扫描件（OCR 可选，未安装时降级为 `needs_ocr`）；
- **采购类型判断**：工程 / 货物 / 服务，自动套用对应写作口径；
- **模版驱动 + 原格式保真**：可按《标书写作要求模版》逐章生成，也可按招标方原始格式保真填充；
- **两册独立**：商务标书、技术标书各自独立封面、目录、页脚页码、签章，不合订；
- **缺失项与填写指引**：逐格填写、必填标记、格式校验、回填后销毁；
- **质检闭环**：一致性自检、评分覆盖、废标风险分级、开标前自查、缺项销项。

核心原则：**格式归招标方，事实归企业库与招标文件，缺口一律显性标注**。不编造业绩、证书、参数、金额、人员。

## 能力矩阵

| 阶段 | 能力 | 产物 |
|---|---|---|
| ① 招标解析 | 多格式提取、正文与格式解析 | 正文分析、标书写作要求模版 |
| ② 类型判定 | 工程 / 货物 / 服务；政采方式、框架协议、EPC 等口径 | 写作口径与目录映射 |
| ③ 评分矩阵 | 评分点 → 分值 → 得分条件 → 章节 → 企业资料 → 策略 | `评分矩阵.json/.md`、`竞争优势.json/.md` |
| ④ 数据准备 | 企业资信回填（只回填 confirmed 字段）、缺失项填写表单 | 填写指引、数据缺口清单 |
| ⑤ 生成标书 | 模版驱动两册或原格式保真 | 逐章 md、商务标书、技术标书、取材清单 |
| ⑥ 质检交付 | 残留槽位、章节齐全、原文未改写、评分覆盖、废标分级 | 检查报告、docx、缺项清单 |

## 交付三件套

1. **商务标书**（docx）——按招标文件要求的商务类章节；
2. **技术标书**（docx）——按招标文件要求的技术类章节；
3. **缺失项与填写指引**——逐格填写、必填标记、格式校验、回填后销毁。

## 核心技能

| 技能 | 作用 |
|---|---|
| **`bid-writing-suite`** | **标书全流程一体技能（唯一入口）**：六阶段流水线——识别分析 → 种类定口径 → 评分矩阵与竞争优势 → 数据准备 → 生成标书 → 质检闭环 |

早期四个技能（`skills_a`、`bid-writing-guide`、`bid-document-generator`、`bid-response-format-parser`）已并入 `bid-writing-suite` 并移除，见 `.skills/README.md`。

## 快速开始

```bash
cd .skills/bid-writing-suite
python -m pip install -r requirements.txt   # Python 3.9+
python scripts/self_test.py                 # 虚构样例自检，不读真实资料
```

完整流程见 [docs/USAGE.md](docs/USAGE.md)。

## 目录结构

```text
.skills/bid-writing-suite/   # 唯一技能（自包含、可移植）
├── SKILL.md                 # 技能入口（渐进式加载）
├── scripts/                 # 20 个可执行工具（标准库优先）
├── references/              # 专业方法与规则
├── examples/                # 合成示例数据
└── requirements.txt
docs/                        # 架构、使用、竞品、审计、安全、无人值守协议
tests/                       # 合成测试与端到端样例
tools/check_git_safety.py    # 企业数据泄露检查（pre-commit / pre-push）
data_workspace/              # 工作区（企业数据与产出不入库）
```

## 数据目录要求

```text
data_workspace/
├── enterprise_credit_data/   # 企业真实资料（只读，严禁入库）
├── project_bidding_data/     # 招标文件与指令（只读）
└── project_work_data/        # 生成产出与归档（严禁入库）
```

| 信息类型 | 存放位置 | 生命周期 |
|---|---|---|
| 招标/采购文件（原始） | `project_bidding_data/` | 只读，不改 |
| 企业资信 | `enterprise_credit_data/`（或 `BID_WORKSPACE` 指向外部目录） | 长期，只读 |
| 项目工作区 | `project_work_data/<项目简称>/` | 长期 |
| 临时填入信息 | 临时目录 / 已填数据.json | 回填后销毁，不留存 |

**企业真实资料不得提交到任何仓库**，详见 [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md)。

## 示例

```bash
S=.skills/bid-writing-suite/scripts
python $S/run_analyze.py --dir 招标文件/ --out 分析/
python $S/scoring_matrix.py --analysis 分析/正文分析.json --template 分析/标书写作要求模版.json --out 分析/评分矩阵
python $S/enterprise_index.py --dir 企业资料/ --out 分析/企业资料索引.json
python $S/evidence_store.py --index 分析/企业资料索引.json --scoring 分析/评分矩阵.json --facts 企业资料/ --out 分析/评分矩阵_含证据
# 人工核对原件后，可追加 --review /私有目录/evidence_review.json --today YYYY-MM-DD 重跑。
python $S/advantage_report.py --facts 企业资料/ --scoring 分析/评分矩阵_含证据.json --profile 分析/企业资料索引.json --out 分析/竞争优势
python $S/chapter_plan.py --scoring 分析/评分矩阵_含证据.json --template 分析/标书写作要求模版.json --advantage 分析/竞争优势.json --out 分析/章节任务卡
python $S/run_generate.py --template 分析/标书写作要求模版.json --project 项目数据.json --credit 企业资料/ --plan 分析/章节任务卡.json --out 生成结果/
python $S/veto_from_analysis.py --analysis 分析/正文分析.json --out 分析/veto.json
python $S/check_bid.py --template 分析/标书写作要求模版.json --project 项目数据.json --out 生成结果/ \
  --scoring 分析/评分矩阵.json --veto 分析/veto.json --report 生成结果/检查报告.json
python $S/verify_docx.py --docx 生成结果/商务标书.docx --report 生成结果/校验.json
```

## 测试

```bash
python tests/run_tests.py        # 单元 + 端到端，共 25 个用例
python tests/evals/run_evals.py  # 10 个业务评估场景，输出量化通过率
```

## 合成演示数据

`demo/synthetic/` 提供一套**完全虚构**的企业资料 + 招标文件 + 评分标准，用于演示与回归：

```bash
python .skills/bid-writing-suite/scripts/enterprise_index.py --dir demo/synthetic/企业资料 --out /tmp/demo_index.json
```

所有文件均标注 `SYNTHETIC DEMO DATA`，与任何真实企业无关；真实资料只允许本地只读使用。

全部使用合成数据；缺少可选依赖（如 pypdf）的用例会明确 skip，不伪造通过。

## 说明

- 本项目为学习 / 比赛用途，各技能目录下的 `SKILL.md` 为唯一权威说明；
- 生成成功只表示程序校验通过，不等于投标合规；报价、盖章与最终决定由使用者负责。

## 参与贡献

1. Fork 本仓库；
2. 新建 `Feat_xxx` 分支；
3. 提交代码并运行 `python tests/run_tests.py` 与 `python tools/check_git_safety.py`；
4. 新建 Pull Request。

## 文档

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 架构与扩展方式
- [docs/USAGE.md](docs/USAGE.md) 使用手册
- [docs/COMPETITOR_ANALYSIS.md](docs/COMPETITOR_ANALYSIS.md) 竞品研究
- [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md) 项目审计
- [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md) 数据安全审计
- [docs/UNATTENDED_PROTOCOL.md](docs/UNATTENDED_PROTOCOL.md) 无人值守协议
- [CHANGELOG.md](CHANGELOG.md) 更新日志
