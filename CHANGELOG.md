# 更新日志

## [未发布] 2026-12-13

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
