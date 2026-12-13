# 使用手册

## 一、准备企业资料

把企业真实资料放进工作区（**不要放进 Git 仓库**）：

```text
data_workspace/enterprise_credit_data/
├── 1-企业证照基本信息/     营业执照、开户许可证、信用代码证明
├── 2-企业信用数据/         信用中国、执行信息、裁判文书
├── 3-企业知识产权/         专利、软著
├── 4-企业资质与证书/       体系认证、行业资质、许可
├── 5-企业奖项与证书/       荣誉、奖项
├── 企业业绩/               合同、验收单、发票
└── 人员资料/               职称、证书、社保
```

也可以用 `enterprise_facts.json` 或 `enterprise_catalog.yaml` 提供结构化事实：

```json
{
  "company": {"name": "XX有限公司", "credit_code": "...", "legal_rep": "...", "registered_capital": "..."},
  "qualification_summary": ["ISO9001 质量管理体系认证"],
  "projects": [{"name": "同类项目A", "year": 2024, "amount": "100万元"}]
}
```

或设置环境变量 `BID_WORKSPACE=/path/to/workspace`。

## 二、准备招标文件

放进 `data_workspace/project_bidding_data/<项目名>/`，支持：

- `.docx`（推荐，解析最完整）
- `.xlsx`（评分表、清单）
- 文字层 PDF（需 `pypdf`）
- 扫描件 PDF / 图片（需 OCR；未安装时输出 `needs_ocr` 并降级）

## 三、准备项目决策值

必须由人提供，禁止模型生成：

```json
{
  "投标报价": 1234567.89,
  "税率": "13%",
  "交货期": "合同签订后30日历天",
  "签署日期": "2026-12-20",
  "是否委托代理人": false,
  "是否联合体投标": false,
  "是否代理商投标": false
}
```

## 四、调用 Skill

```bash
S=.skills/bid-writing-suite/scripts

# 1) 解析招标文件 → 正文分析 + 写作要求模版
python $S/run_analyze.py --dir 招标文件/ --out 分析/

# 2) 评分矩阵（可选 --analysis 从正文分析提取；推荐手工/模型整理 评分标准.json 后传入）
python $S/scoring_matrix.py --analysis 分析/正文分析.json \
  --template 分析/标书写作要求模版.json --out 分析/评分矩阵

# 2.5) 企业资料索引 + 证据匹配（只读文件名/指纹，不复制内容）
python $S/enterprise_index.py --dir 企业资料/ --out 分析/企业资料索引.json [--cache 分析/企业资料索引.json]
python $S/evidence_store.py --index 分析/企业资料索引.json --scoring 分析/评分矩阵.json \
  --facts 企业资料/ --out 分析/评分矩阵_含证据
# 复核原件后重跑上一步，追加 --review /私有目录/evidence_review.json --today YYYY-MM-DD

# 3) 竞争优势分析
python $S/advantage_report.py --facts 企业资料/ --scoring 分析/评分矩阵_含证据.json \
  --profile 分析/企业资料索引.json --out 分析/竞争优势

# 3.5) 章节任务卡（评分点 → 章节，生成阶段必须消费）
python $S/chapter_plan.py --scoring 分析/评分矩阵_含证据.json \
  --template 分析/标书写作要求模版.json --advantage 分析/竞争优势.json --out 分析/章节任务卡

# 4) 缺失项填写指引
python $S/make_form.py --template 分析/标书写作要求模版.json --out 待填清单.html

# 5) 生成（路径 A：模版驱动）
python $S/run_generate.py --template 分析/标书写作要求模版.json \
  --project 项目数据.json --credit 企业资料/ --plan 分析/章节任务卡.json --out 生成结果/

# 5') 生成（路径 B：原格式保真）
python $S/bid_suite.py generate --tender 响应格式.docx --outdir 生成结果/ \
  --enterprise-data 企业资料/enterprise_facts.json

# 5.5) 否决条款桥接（正文分析 → veto.json，人工复核后使用）
python $S/veto_from_analysis.py --analysis 分析/正文分析.json --out 分析/veto.json

# 6) 质检
python $S/check_bid.py --template 分析/标书写作要求模版.json --project 项目数据.json \
  --out 生成结果/ --scoring 分析/评分矩阵.json --veto 分析/veto.json \
  --report 生成结果/检查报告.json

# 7) DOCX 回读校验（最终文件，不是中间 md）
python $S/verify_docx.py --docx 生成结果/商务标书.docx --report 生成结果/校验.json
```

## 五、输出文件说明

| 文件 | 含义 |
|---|---|
| `正文分析.json/.md` | 项目信息、关键条款、否决条款、技术参数、评分表 |
| `标书写作要求模版.json/.md` | 逐章写作要求、槽位字典、校验点、待确认项 |
| `评分矩阵.json/.md` | 评分点、分值、章节映射、覆盖率、校验问题 |
| `评分矩阵_含证据.json` | 评分条款指纹、候选原件、逐项核验结论及核验基准日 |
| `竞争优势.json/.md` | 待核验的优势线索、资料来源、对应评分点、资料缺口 |
| `章节任务卡.json/.md` | 逐章评分点、分值、得分条件、招标原文证据、优势与缺口 |
| `企业资料索引.json` | 只读的文件名/分类/大小/同名冲突（不含正文） |
| `00_取材清单.json` | 逐章记录资信来源、项目数据、占位、承载的评分点 |
| `00_生成清单.md` | 产出章节、跳过章节、待补/残留槽位 |
| `商务标书.docx` / `技术标书.docx` | 两册独立成册、各自编目 |
| `检查报告.json` | 错误、警告、待补、评分覆盖、废标风险等级 |

## 六、废标条款清单

`--veto` 接受：

```json
{"items": [
  {"id": "DQ-001", "type": "invalidBid", "content": "未提供营业执照",
   "severity": "critical", "keywords": ["营业执照"]}
]}
```

- `type`：`invalidBid`（资格性）或 `rejectionItem`（符合性）；
- `keywords`：用于在生成文件中检索响应是否存在，找不到则计入未响应；
- `check_bid.py` 按未响应项的最高严重度输出 `risk_level`（high/medium/low）。

## 七、常见问题

| 现象 | 处理 |
|---|---|
| 扫描件解析输出 `needs_ocr` | 安装 OCR 依赖后重跑，或用可复制文字的版本 |
| 评分点合计不等于总分 | 检查是否漏提子项/重复计提，补全后重跑 |
| 评分点未落章（阻断） | 在评分标准里补 `chapter`，或在模版里增加对应章节 |
| 企业资信冲突提示 | 以受治理字典（catalog）为准，人工核对后修正 |
| 生成后仍有 `【待补】` | 按 `00_生成清单.md` 补件，补充后重跑 |
| docx 排版不理想 | 用 `finalize_navigation.py` 定稿目录页码，再人工视觉验收 |

企业资料索引、核验记录及下游产物保存在仓库外。逐项核验格式见 [证据核验记录](../.skills/bid-writing-suite/references/content-evidence-rules.md#10-逐项证据核验记录)。
