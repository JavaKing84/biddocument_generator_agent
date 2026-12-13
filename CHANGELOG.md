# 更新日志

格式：按里程碑记录，包含变更、影响文件、验证方式。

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

### 待完成（后续里程碑）
- 评分矩阵、竞争优势分析、评分项→章节映射、取材清单、解析证据字段
- 合规检查分类与风险等级
- 合成测试与端到端样例
- README / ARCHITECTURE / USAGE / UNATTENDED_PROTOCOL / FINAL_DELIVERY_REPORT
