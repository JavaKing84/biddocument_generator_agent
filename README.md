# BidDocument Generator Agent

专业投标（标书）生成 Skill：把一个招标/采购文件 + 企业真实资料 + 项目决策值，变成可交付审核的投标文件。

本仓库是一个 **AI Agent Skill**（`SKILL.md` + `scripts/` + `references/` + `examples/`），不是 SaaS 平台，也不依赖数据库、消息队列或前端服务。

## 能力

| 阶段 | 能力 | 产物 |
|---|---|---|
| ① 招标解析 | docx / xlsx / 文字 PDF 提取；扫描件走可选 OCR 并优雅降级 | 正文分析、标书写作要求模版 |
| ② 类型判定 | 工程 / 货物 / 服务；政采方式、框架协议、EPC 等口径 | 写作口径与目录映射 |
| ③ 评分矩阵 | 评分点 → 分值 → 得分条件 → 章节 → 企业资料 → 策略 | `评分矩阵.json/.md`、`竞争优势.json/.md` |
| ④ 数据准备 | 企业资信回填（只回填 confirmed 字段）、缺失项填写表单 | 填写指引、数据缺口清单 |
| ⑤ 生成标书 | 模版驱动两册（商务/技术）或原格式保真 | 逐章 md、商务标书、技术标书、取材清单 |
| ⑥ 质检交付 | 残留槽位、章节齐全、原文未改写、评分覆盖、废标风险分级 | 检查报告、docx、缺项清单 |

核心原则：**格式归招标方，事实归企业库与招标文件，缺口一律显性标注**。不编造业绩、证书、参数、金额、人员。

## 快速开始

```bash
cd .skills/bid-writing-suite
python -m pip install -r requirements.txt
python scripts/self_test.py          # 虚构样例自检
```

在 Agent 中使用时，把 `.skills/bid-writing-suite` 放进对应平台的 skills 目录，或把 `SKILL.md` 注入系统提示，脚本按需调用。完整流程见 [docs/USAGE.md](docs/USAGE.md)。

## 目录结构

```text
.skills/bid-writing-suite/
├── SKILL.md                 # 技能入口（渐进式加载）
├── scripts/                 # 可执行工具（标准库优先）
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

`enterprise_credit_data` 也可用环境变量 `BID_WORKSPACE` 指向外部目录。**企业真实资料不得提交到任何仓库**，详见 [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md)。

## 示例

```bash
S=.skills/bid-writing-suite/scripts
python $S/run_analyze.py --dir 招标文件/ --out 分析/
python $S/scoring_matrix.py --analysis 分析/正文分析.json --template 分析/标书写作要求模版.json --out 分析/评分矩阵
python $S/advantage_report.py --facts 企业资料/ --scoring 分析/评分矩阵.json --out 分析/竞争优势
python $S/run_generate.py --template 分析/标书写作要求模版.json --project 项目数据.json --out 生成结果/
python $S/check_bid.py --template 分析/标书写作要求模版.json --project 项目数据.json --out 生成结果/ \
  --scoring 分析/评分矩阵.json --veto 分析/废标条款.json --report 生成结果/检查报告.json
```

## 测试

```bash
python tests/run_tests.py
```

全部使用合成数据；缺少可选依赖（如 pypdf）的用例会明确 skip，不伪造通过。

## 注意事项

1. 生成成功只表示程序校验通过，不等于投标合规；报价、盖章、最终决定由使用者负责。
2. 扫描件解析需要 OCR 依赖，未安装时输出 `needs_ocr` 并降级，不中断流程。
3. 企业资料只用于本地回填，请勿上传到未授权的外部服务。

## 文档

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 架构与扩展方式
- [docs/USAGE.md](docs/USAGE.md) 使用手册
- [docs/COMPETITOR_ANALYSIS.md](docs/COMPETITOR_ANALYSIS.md) 竞品研究
- [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md) 项目审计
- [docs/SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md) 数据安全审计
- [docs/UNATTENDED_PROTOCOL.md](docs/UNATTENDED_PROTOCOL.md) 无人值守协议
- [CHANGELOG.md](CHANGELOG.md) 更新日志
