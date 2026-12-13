# BidDocument Generator Agent

面向招标响应编制的 AI Agent Skill。它帮助使用者分析招标文件、梳理评分要求、核对企业证明材料，并生成商务标和技术标的待审核稿。

技能入口是 [bid-writing-suite](.skills/bid-writing-suite/SKILL.md)。企业事实以真实资料为依据，缺失信息保留待补标记，最终内容和投标决定由使用者审核。

## 能做什么

| 工作环节 | 能力和产物 |
| --- | --- |
| 招标文件分析 | 提取正文、格式和评分信息，生成正文分析及写作要求模板 |
| 评分与资料匹配 | 将评分点关联章节和企业资料，生成评分矩阵、证据状态和章节任务卡 |
| 标书生成 | 按写作模板生成商务标、技术标及缺项提示，也支持按响应格式填充 |
| 检查与交付 | 检查评分覆盖、否决条款和材料状态，生成 Word 并回读检查 |

支持 DOCX、XLSX、文本 PDF 等输入。扫描件需要可选 OCR 依赖，未识别的内容需要人工核对。生成稿中的报价、签章、证明材料和响应内容需要最终审核。

## 快速开始

在仓库根目录安装依赖并运行自检：

```bash
python3 -m pip install -r .skills/bid-writing-suite/requirements.txt
python3 .skills/bid-writing-suite/scripts/self_test.py
```

使用支持 Agent Skills 的工具时，将 [.skills/bid-writing-suite](.skills/bid-writing-suite/) 安装或提供给 Agent，并按工具的技能发现方式加载 [SKILL.md](.skills/bid-writing-suite/SKILL.md)。也可以直接运行技能目录中的 Python 脚本。

## 试运行

仓库提供虚构的招标、企业和项目数据。以下命令生成企业资料索引和评分矩阵：

```bash
S=.skills/bid-writing-suite/scripts
python3 "$S/enterprise_index.py" --dir demo/synthetic/企业资料 --out /tmp/demo_index.json
python3 "$S/scoring_matrix.py" --scoring demo/synthetic/评分标准.json \
  --template demo/synthetic/标书写作要求模版.json --out /tmp/demo_matrix
python3 "$S/evidence_store.py" --index /tmp/demo_index.json \
  --scoring /tmp/demo_matrix.json --facts demo/synthetic/企业资料 --out /tmp/demo_evidence
```

完整的任务卡、生成和 Word 检查步骤见 [合成演示](demo/synthetic/README.md)。真实项目的输入、核验记录和生成结果应放在仓库外。

## 真实项目的工作流程

1. 收集招标文件、企业资料和项目数据，运行招标文件分析。
2. 核对评分矩阵中的分值、条件和章节映射，建立企业资料索引。
3. 根据候选材料人工核对主体、适用范围、日期和原件位置，将核验记录保存在私有目录。评分条款或原件发生变化时重新核验。
4. 生成章节任务卡和标书待审核稿，检查缺项、否决条款及 Word 输出，再进行人工定稿。

逐项核验记录的格式和使用方法见 [证据规则](.skills/bid-writing-suite/references/content-evidence-rules.md)。具体命令及输入输出见 [使用手册](docs/USAGE.md)。

企业原始资料及其索引、核验记录和生成物可能包含敏感信息，应保存在本地私有位置，避免提交远程仓库。提交前可以运行 `python3 tools/check_git_safety.py` 辅助检查。

## 项目结构

```text
.skills/bid-writing-suite/
├── SKILL.md         技能入口和工作流程
├── scripts/         解析、生成、核验工具
├── references/      写作和证据规则
├── examples/        示例数据
└── requirements.txt Python 依赖
demo/synthetic/      合成演示
tests/               自动化测试与评估
docs/                使用、架构和项目研究文档
tools/               仓库安全检查工具
```

## 验证与文档

```bash
python3 tests/run_tests.py
python3 tests/evals/run_evals.py
python3 tools/check_git_safety.py
```

- [使用手册](docs/USAGE.md)和[架构说明](docs/ARCHITECTURE.md)
- [竞品分析](docs/COMPETITOR_ANALYSIS.md)和[更新日志](CHANGELOG.md)
- [数据安全审计](docs/SECURITY_AUDIT.md)
