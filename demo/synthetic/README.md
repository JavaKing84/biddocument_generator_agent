# SYNTHETIC DEMO DATA（合成演示数据）

本目录全部为**虚构数据**，仅用于演示与回归测试，与任何真实企业、项目、人员无关。

- 企业名称、统一社会信用代码、地址、电话均为虚构；
- 人员姓名为“示例”占位；
- 合同金额、项目名称、证书编号均为虚构；
- 不含任何真实公章、身份证、营业执照或客户资料。

## 演示流程

```bash
S=.skills/bid-writing-suite/scripts

# 1) 资料索引（对合成资料目录）
python $S/enterprise_index.py --dir demo/synthetic/企业资料 --out /tmp/demo_index.json

# 2) 评分矩阵
python $S/scoring_matrix.py --scoring demo/synthetic/评分标准.json \
    --template demo/synthetic/标书写作要求模版.json --out /tmp/demo_matrix

# 3) 证据匹配（评分点 → 企业资料）
python $S/evidence_store.py --index /tmp/demo_index.json --scoring /tmp/demo_matrix.json \
    --facts demo/synthetic/企业资料 --out /tmp/demo_matrix_evidenced

# 4) 竞争优势
python $S/advantage_report.py --facts demo/synthetic/企业资料 \
    --scoring /tmp/demo_matrix_evidenced.json --profile /tmp/demo_index.json --out /tmp/demo_adv

# 5) 章节任务卡
python $S/chapter_plan.py --scoring /tmp/demo_matrix_evidenced.json \
    --template demo/synthetic/标书写作要求模版.json --advantage /tmp/demo_adv.json --out /tmp/demo_plan

# 6) 生成 + 质检 + Word
python $S/run_generate.py --template demo/synthetic/标书写作要求模版.json \
    --project demo/synthetic/项目数据.json \
    --plan /tmp/demo_plan.json --out /tmp/demo_out
python $S/check_bid.py --template demo/synthetic/标书写作要求模版.json \
    --project demo/synthetic/项目数据.json --out /tmp/demo_out/生成结果 \
    --scoring /tmp/demo_matrix_evidenced.json --report /tmp/demo_out/检查报告.json
python $S/verify_docx.py --docx "/tmp/demo_out/商务标书.docx"
python $S/verify_docx.py --docx "/tmp/demo_out/技术标书.docx"
```

第 3 步展示未人工核验的初稿。可使用 [逐项证据核验记录](../../.skills/bid-writing-suite/references/content-evidence-rules.md#10-逐项证据核验记录) 为合成原件添加定位和指纹，然后重跑第 3 至 6 步。
