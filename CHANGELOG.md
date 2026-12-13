# 更新日志

## 2026-12-14

- 企业资料索引默认过滤解包媒体，以精确文件元数据校验指纹缓存。
- 企业证明按评分条款、原件版本和来源位置逐项复核。生成稿保留待补状态，竞争优势报告标出待核线索。
- [竞品对照和本轮验证](docs/COMPETITOR_ANALYSIS.md#2026-12-14-评分证据复核)。

## [第三轮] 2026-12-13

### 真实企业资料本地研究（脱敏）
- 新增 `docs/ENTERPRISE_DATA_ANALYSIS.md`：只读盘点 276 目录 / 5,214 文件 / 约 7.7GB，文件类型分布、51 组重复、通用目录→优势维度映射、空字段模板与数据边界；不含任何客户名称、人员、证件号、合同金额
- 新增 `demo/synthetic/`：完全虚构的企业资料、招标文件、评分标准、写作模版与项目数据，逐文件标注 `SYNTHETIC DEMO DATA`

### 企业资料索引与证据匹配（核心）
- `enterprise_index.py`：新增 sha256 内容指纹、`--cache` 增量扫描、有效期推断（文件名“有效期至 YYYY-MM”）、同名冲突与重复组、分类扩展为 8 类 + 待识别
- 新增 `scripts/evidence_store.py`：评分点 → 企业证据的确定性匹配，输出 VERIFIED / PENDING / MISSING / EXPIRED / CONFLICT / NOT_REQUIRED 与完整度；价格类不误判为缺失
- `chapter_plan.py`：任务卡与摘要携带 `evidence_status` 与状态分布
- `check_bid.py`：证据过期、证据冲突阻断（error），待核验提示（warn）

### 安全
- `tools/check_git_safety.py`：新增私有目录/OCR/公章/身份证类路径规则、`*.pfx`、`--history-all` 全历史扫描（只输出 SHA+路径）、合成数据白名单
- `.gitignore`：补充 `enterprise_credit_data/`、`private_data/`、OCR/私有索引派生目录、公章/营业执照/身份证文件名与 `*.pfx`
- `docs/SECURITY_AUDIT.md`：新增第三轮复扫结果（220 条历史命中分类、关键提交、处置建议）；GitHub 保持暂停推送

### 测试与文档
- 新增 `tests/test_evidence.py`：证据状态分支、匹配/缺失、过期优先、索引增量与有效期解析、安全路径规则、合成数据标记；测试总数 25
- `self_test.py` 核心脚本增至 20
- `SKILL.md`、`README.md`、`docs/USAGE.md`、`docs/ARCHITECTURE.md`、`docs/UNATTENDED_PROTOCOL.md` 同步新流程与暂停规则

## [第二轮] 2026-12-13

### 审计与竞品研究
- 新增 `docs/SECOND_ROUND_AUDIT.md`：以代码/测试证据复核第一轮成果，逐项五档标注（发现"评分矩阵未接入生成""证据链断在解析层""DOCX 无目录/页码/回读"等真实缺口）
- 新增 `docs/SECOND_ROUND_COMPETITOR_ANALYSIS.md`：10 个高 Star 仓库源码级研究（含 Star/许可证/研究日期），列明吸收与拒绝清单

### 生成链路（核心）
- 新增 `scripts/chapter_plan.py`：评分矩阵按章聚合为《章节任务卡》，生成阶段用 `--plan` 消费；narrative 章按评分点分节（标题贴评分措辞、得分条件、招标依据页码、企业证明）
- `generate_from_template.py` / `run_generate.py`：新增 `--plan`；逐章取材清单记录承载的评分点；修复章节标题重复输出
- `check_bid.py`：修复报价检查重复告警；新增税率/工期/签署日期跨章一致性；新增"评分点映射章节必须真实产出"的阻断；条件章改按标题语义判定，不再硬编码 ch02a/ch03/ch07f

### 证据与合规
- `analyze_body.py`：`all_text` 保留页码/工作表名，新增 `否决条款证据`（文件+页码），否决句不再丢失出处
- 新增 `scripts/veto_from_analysis.py`：正文分析 → `veto.json`（invalidBid/rejectionItem、严重度、关键词、页码证据）

### 企业资料
- 新增 `scripts/enterprise_index.py`：只读资料目录，按文件名归入七维度，输出索引与同名冲突；不复制、不读正文
- `enterprise_data.py`：显式目录增加有限深度发现（真实资料常在 `_catalog/` 子目录），修复"传入目录却读不到任何字段"
- `advantage_report.py`：支持 `--profile` 资料索引；优势表述改为维度化措辞 + 条数 + "可核对"指向

### Word 交付
- `render_docx.py`：新增目录域（TOC）、页眉、页脚页码；保存后重新打开校验标题/表格数量
- 新增 `scripts/verify_docx.py`：最终 DOCX 回读校验（标题/表格/页面/页脚 PAGE 域/残留占位），输出 JSON

### 测试与评估
- 新增 `tests/test_round2.py`：覆盖任务卡、生成消费、veto 桥接、条件章语义、资料索引、嵌套 catalog 发现、DOCX 回读；测试总数 18
- 新增 `tests/evals/run_evals.py` + 10 个评估场景：确定性断言 + 自动通过率；OCR 场景如实跳过、写作质量留人工
- `self_test.py`：核心脚本清单扩到 19 个

### 文档
- `SKILL.md`：description 改为纯触发描述；新增 3.5 章节任务卡、交付门槛五条；脚本表与导航更新
- `docs/ARCHITECTURE.md`、`docs/USAGE.md`、`references/scoring-strategy.md`、`references/competitive-advantage.md` 同步新流程

## [第一轮] 2026-12-13

### 安全（P0）
- 从 Git 索引移除 `data_workspace/` 下企业真实资料、OCR 派生产物与响应 docx（本地文件保留）
- 清除 `skills_a` 脚本与 `template-spec.md` 中硬编码的真实企业/个人信息，改为占位符
- 重写 `.gitignore`：企业数据、生成产物、凭据、缓存一律排除
- 新增 `tools/check_git_safety.py`，安装 `pre-commit` / `pre-push` 钩子
- 新增 `docs/SECURITY_AUDIT.md`

### 研究（P1）
- 新增 `docs/COMPETITOR_ANALYSIS.md`：9 个竞品的源码级对比、吸收清单与不引入清单

### 审计（P2）
- 新增 `docs/PROJECT_AUDIT.md`：14 项能力逐项结论、真实缺口清单、依赖评估

### 功能（P3）
- 新增 `scripts/scoring_matrix.py`：评分点结构化、分值合计校验、评分项→章节映射、覆盖率
- 新增 `scripts/advantage_report.py`：七维度竞争优势提炼，证据路径与资料缺口
- 新增 `references/scoring-strategy.md`、`references/competitive-advantage.md`
- `generate_from_template.py`：接入 `--credit` 企业资信回填（此前参数未生效），输出 `00_取材清单.json`
- `check_bid.py`：修复 `post_process` 导入错误；新增 `--scoring` 评分覆盖与 `--veto` 废标分类/风险分级；新增 `--report`
- `SKILL.md`：frontmatter 规范化，六阶段流水线，脚本与导航表更新
- 技能收敛：删除 `bid-writing-guide`、`bid-document-generator`、`bid-response-format-parser`、`skills_a`（内容已并入 suite，可回溯 Git 历史）

### 测试（P4）
- 新增 `tests/`：解析、评分矩阵、竞争优势、端到端生成、Git 安全五类测试，全部使用合成样例
- `tests/run_tests.py` 统一入口；缺 pypdf 的 PDF 用例明确 skip

### 文档（P5）
- 重写 `README.md` / `README.en.md`
- 新增 `docs/ARCHITECTURE.md`、`docs/USAGE.md`、`docs/UNATTENDED_PROTOCOL.md`
- 新增 `docs/FINAL_DELIVERY_REPORT.md`
