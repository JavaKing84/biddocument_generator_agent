# 企业资料本地分析（脱敏）

- 分析日期：2026-12-13
- 数据位置：`/home/user/Dev/Projects/pyproject/enterprise_credit_data`（**只读**）
- 分析方式：本地只读扫描目录、统计文件类型与体量、读取 JSON 的**字段名**、阅读目录结构；**未**输出任何真实企业名称、人员姓名、证件号、公章、合同金额或正文内容。
- 结论用途：设计通用的资料分类、索引、证据匹配与评分点映射能力，不包含客户特定信息。

## 一、体量统计（仅聚合值）

| 指标 | 数值 |
|---|---|
| 目录数 | 276 |
| 文件数 | 5,214 |
| 总大小 | 约 7.7 GB |
| 空目录 | 2 |
| 重复内容组（sha256 相同） | 51 组 / 276 个冗余文件 |
| 压缩包 | 1 个（约 3.4 GB，内含资料副本） |

### 文件类型分布（前 12）

| 扩展名 | 数量 | 体量 |
|---|---|---|
| .jpg | 2,996 | 712 MB |
| .png | 1,459 | 1,209 MB |
| .docx | 307 | 2,269 MB |
| .txt | 307 | 0.4 MB |
| .jpeg | 116 | 24 MB |
| .yaml | 8 | 1.2 MB |
| 无扩展名 | 7 | <0.1 MB |
| .json | 4 | 0.1 MB |
| .pdf | 4 | 7.2 MB |
| .md | 3 | 0.1 MB |
| .tsv | 2 | 0.1 MB |
| .rar | 1 | 3,468 MB |

**对 Skill 的含义**：

1. 图片占绝对多数（扫描件/证照），必须支持 OCR 或至少"文件名 + 人工核验"路径；不能假设都有文本层。
2. .docx 体量大，说明大量资料是"图片嵌入 Word"的证照册，解析要能处理内嵌图片与表格。
3. 存在重复文件与超大压缩包：索引必须有内容指纹，避免重复解析与重复计数。

## 二、目录结构（通用分类，不含企业信息）

实际资料的顶层结构可归纳为 16 类，与我们预置的七维优势模型可以一一映射：

| 实际目录类别（通用化） | 文件形态 | 对应优势维度 | 用途 |
|---|---|---|---|
| 企业证照基本信息 | 图片 + JSON | 资质 | 资格性审查、投标函主体信息 |
| 企业信用数据 | docx（截图） | 信誉 | 信用中国/裁判文书等无不良记录 |
| 企业知识产权 | docx | 技术 | 专利、软著加分 |
| 企业资质与证书 | docx | 资质 | 体系认证、行业许可 |
| 企业奖项与证书 | docx | 信誉 | 荣誉加分 |
| 企业经营业绩 | docx + JSON | 业绩 | 同类项目、合同金额、客户 |
| 财务与审计（散落在静态模板） | docx | 财务 | 财务报表、审计报告 |
| 人员与授权基础资料 | 图片/docx | 人员 | 法人、代理人、项目经理 |
| 供应商基本情况表 | docx | 资质/财务 | 供应商准入 |
| 产品技术特性参数表 | docx | 技术 | 参数响应 |
| 货物组件材料配置表 | docx | 技术 | 配置清单 |
| 产品检测检验报告 | docx（按产品线分 9 组） | 技术 | 检测能力与产品合规 |
| 生产资料 | docx | 生产 | 生产/检验设备清单 |
| 生产设备 / 检验设备 | docx + JSON | 生产 | 产能与检测能力 |
| 静态模板文档 | docx | 服务/信誉 | 承诺书、售后方案、偏差表 |
| 补充与待归类 | docx/pdf | 待识别 | 不确定文件，保留人工判定 |

> 未发现可直接映射为"服务"的独立大目录，服务类证据主要来自静态模板中的售后/培训/应急文档——这就是 `classify()` 需要同时看**文件名关键词**而非仅顶层目录的原因。

## 三、通用字段结构（空模板，非真实值）

从 JSON 的键名（不读取值）抽象出的通用结构：

```json
{
  "document_id": "DOC-EXAMPLE-001",
  "category": "enterprise_performance",
  "document_type": "project_contract",
  "title": "示例项目名称",
  "project_name": null,
  "contract_amount": null,
  "contract_date": null,
  "owner": null,
  "source_path": "enterprise_data/enterprise_performance/example.pdf",
  "page_number": null,
  "expires": null,
  "sha256": null,
  "parse_status": "pending",
  "verification_status": "pending",
  "evidence_status": "PENDING"
}
```

企业事实文件可抽象为：

```json
{
  "company": {"name": null, "credit_code": null, "legal_person": null, "address": null},
  "qualifications": [{"name": null, "no": null, "valid_until": null}],
  "projects": [{"name": null, "amount": null, "year": null, "customer": null}],
  "staff": [{"name": null, "title": null, "cert": null, "years": null}],
  "technology": [{"name": null, "no": null}]
}
```

（以上均为空值模板，不含任何真实字段值。）

## 四、真实文档暴露出的格式问题（通用）

在只读抽样中确认的通用问题，已转化为 Skill 的处理能力：

| 现象 | 对生成的影响 | Skill 处理 |
|---|---|---|
| 大量证照是图片或图片嵌入 docx | 文本解析拿不到内容 | 索引记录文件与类别，正文写"详见附件第 N 页"，不臆造证书编号 |
| 同一证书多份副本（重复组 51） | 证据重复引用、页码混乱 | 索引按 sha256 去重并标记冲突 |
| 文件名含"有效期至 YYYY-MM" | 过期证书被误用 | `enterprise_index` 推断 `expires`，`evidence_store` 判 EXPIRED |
| 业绩以合同 docx + 汇总 JSON 并存 | 金额/日期可能不一致 | 以 JSON 为结构化来源，docx 为证明附件，冲突时标 CONFLICT |
| 静态模板中夹带企业专名 | 直接复用会泄露 | 模板只取结构，专名走 `项目数据.json` 回填 |

## 五、数据使用边界（本项目的硬约束）

允许：本地只读扫描、聚合统计、结构分析、通用规则提炼、合成数据测试。

禁止：把原始文件/公章/身份证/合同/OCR 结果/真实索引/真实投标文件提交到任何仓库；把真实资料发给第三方模型或在线 OCR；在公开演示中使用真实企业信息。

执行情况：

- 仓库中无企业原始文件（`git ls-files` + `check_git_safety.py` 验证）；
- 本轮新增的演示数据全部位于 `demo/synthetic/`，逐文件标注 `SYNTHETIC DEMO DATA`；
- 索引默认输出到资料目录上一级，且被 `.gitignore` 排除。

## 六、由真实结构反推的能力清单

| 真实观察 | 落到的代码 |
|---|---|
| 文件按业务类别分目录 | `enterprise_index.classify()` 八类 + 待识别 |
| 证照有有效期 | `infer_expiry()` + `evidence_store.EXPIRED` |
| 一证多份 | sha256 重复组 + `CONFLICT` |
| 业绩有结构化 JSON | `evidence_store` 读取 facts，标记 PENDING |
| 评分点与资料需对应 | `evidence_store.match_items()` 输出逐条证据与状态 |
| 价格类不需要证明材料 | `NOT_REQUIRED` 状态，避免虚报缺失 |
| 表格/参数在 docx | 沿用 `extract.py`，输出保留页码/工作表名 |
