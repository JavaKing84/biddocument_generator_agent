# BidDocument_Generator_Agent

**投标书自动识别与生成智能体**：把一套「招标/采购文件 + 企业资信 + 项目决策值」变成可交付的 **商务标书 + 技术标书 + 缺失项与填写指引**。

## 项目简介

本项目基于可移植的 **Agent 技能（Skill）** 搭建招投标标书生成框架，覆盖从「读招标文件」到「交付两册标书」的全流程：

- **多格式解析**：docx / xlsx / 文字 PDF / 扫描件（OCR）；
- **采购类型判断**：自动识别 工程 / 货物 / 服务，调用对应写作口径；
- **模版驱动 + 原格式保真**：既可按《标书写作要求模版》逐章生成，也可按招标方原始格式保真填充；
- **两册独立**：商务标书、技术标书各自独立封面、目录、页脚页码、签章，不合订；
- **缺失项与填写指引**：填入回档模式，逐格填写、格式校验、用完销毁；
- **质检闭环**：一致性自检、开标前自查、缺项清单与销项。

核心原则：**格式归招标方，事实归企业库与招标文件，缺口一律显性标注**。不编造业绩、证书、参数、金额、人员。

## 核心技能

| 技能 | 作用 |
|---|---|
| **`bid-writing-suite`** | **标书全流程一体技能（推荐入口）**：五阶段流水线——识别分析 → 种类定口径 → 数据准备 → 生成标书 → 质检闭环 |
| `skills_a` | 标书生成总框架：交付三件套、类型判断→模板选择、缺失项填写指引（SDT 内容控件 + 审核） |
| `bid-writing-guide` | 写作方法与质量规范：版式规范、各章写法、废标雷区、分册目录编号 |
| `bid-document-generator` | 标书生成组件 |
| `bid-response-format-parser` | 招标响应格式解析组件 |

## 五阶段流水线

```text
①识别分析          ②种类定口径        ③数据准备           ④生成标书            ⑤质检闭环
run_analyze.py  →  tender-types.md →  make_form.py /  →  generate_bid.py  →  check_bid.py /
（正文分析+模版）    （三问识别法）      run_generate.py     或 run_generate.py    evaluate_bid.py /
                                       （企业资信）        （两条路径）          finalize_navigation.py
```

- 阶段①③④⑤有脚本支撑，阶段②是写作决策——先选对口径，再动笔；
- 每阶段产出都是下一阶段的输入契约；信息不足时**停下来问**，不臆造。

## 交付三件套

1. **商务标书**（docx）——按招标文件要求的商务类章节；
2. **技术标书**（docx）——按招标文件要求的技术类章节；
3. **缺失项与填写指引**（docx，填入回档模式）——逐格填写、红色★标必填、格式校验、回填后销毁。

## 目录结构

```text
.skills/                      # 技能集（自包含、可移植）
  bid-writing-suite/          # 全流程一体技能（主），含 19 个脚本 + 12 份参考
  skills_a/                   # 总框架：两册生成 / 填写指引 / 回档审核
  bid-writing-guide/          # 写作方法与质量规范
  bid-document-generator/     # 生成组件
  bid-response-format-parser/ # 格式解析组件
  README.md
data_workspace/               # 数据
  project_bidding_data/       #   招标文件（原始，只读）
  enterprise_credit_data/     #   企业资信库
  project_work_data/          #   项目工作区（正文分析/写作模版/生成结果）
tools/                        # 辅助脚本
```

## 环境与安装

- **Python 3.9+**（OCR 为可选依赖）
- 安装依赖：

```bash
cd .skills/bid-writing-suite
python -m pip install -r requirements.txt
# 运行自检（虚构数据，不读真实资料）
python scripts/self_test.py
```

## 快速使用

```bash
# ① 识别分析：多格式提取 + 正文解析 + 格式解析（产出正文分析 + 写作模版）
python .skills/bid-writing-suite/scripts/run_analyze.py --dir <招标文件目录> --out <项目输出目录>

# ② 定口径：读 references/tender-types.md，判断工程/货物/服务
# ③ 数据准备：生成缺失项填写指引，用户填写后导出「已填数据.json」
python .skills/bid-writing-suite/scripts/make_form.py --template <标书写作要求模版.json> --out 缺失项与填写指引.html

# ④ 生成标书：回填并生成商务标书 + 技术标书
python .skills/bid-writing-suite/scripts/run_generate.py --template <标书写作要求模版.json> --project 已填数据.json --out <项目输出目录> --type 货物 --destroy-input

# ⑤ 质检：一致性自检 + 开标前自查
python .skills/bid-writing-suite/scripts/check_bid.py --template <标书写作要求模版.json> --project 已填数据.json --out <项目输出目录>/生成结果
```

## 信息存放与隐私约定（全程遵守）

| 信息类型 | 存放位置 | 生命周期 |
|---|---|---|
| 招标/采购文件（原始） | `data_workspace/project_bidding_data/` | 只读，不改 |
| 企业资信 | `data_workspace/enterprise_credit_data/` | 长期 |
| 项目工作区 | `data_workspace/project_work_data/<项目简称>/` | 长期 |
| **临时填入信息（敏感）** | 临时目录 / 已填数据.json | **回填后即销毁**，不留存、不入档 |

## 参与贡献

1. Fork 本仓库；
2. 新建 Feat_xxx 分支；
3. 提交代码；
4. 新建 Pull Request。

## 说明

- 本项目为学习 / 比赛用途（华为 ICT），未来可迁移至华为生态；
- 各技能目录下的 `SKILL.md` 为唯一权威说明，使用时以对应技能为准。
