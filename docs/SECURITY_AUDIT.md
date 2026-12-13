# 安全审计报告（企业数据与 Git 泄露）

> 第三轮（2026-12-13）复扫补充见文末「八、第三轮复扫结果」；本轮未重写历史、未推送 GitHub。

- 审计日期：2026-12-13
- 审计范围：本地仓库 `/home/user/Dev/Projects/pyproject/biddocument`、三个远端（`upstream`、`gitee`、`github`）、企业数据目录 `/home/user/Dev/Projects/pyproject/enterprise_credit_data`
- 审计方法：`git ls-files`、`git ls-tree`、`git log --diff-filter=A`、`git ls-remote` 结果核对，GitHub REST API 可见性查询，全仓库文本检索（手机号、身份证号、统一社会信用代码、企业名称）

## 一、结论摘要

| 项目 | 结果 |
|---|---|
| 企业数据是否进入本地 Git 历史 | 是（提交 `b8cc410` 引入） |
| 企业数据是否已推送远端 | 是，`upstream/develop`、`gitee/develop`、`github/develop` 三个分支均包含 |
| 公开仓库暴露 | **是**：`github.com/JavaKing84/biddocument_generator_agent` 为 **public**，企业数据可被任意人下载 |
| Gitee 远端可见性 | 匿名访问返回 403 / Not Found，判定为非公开（组织教育版仓库）；SSH 有推送权限 |
| 本地企业原始文件 | 完整保留，未删除 |
| 当前 HEAD 是否仍跟踪企业数据 | 否（本次已从索引移除） |

## 二、暴露范围明细

### 1. 已进入版本库的企业数据

提交 `b8cc410`（"feat: 新增 bid-document-generator 标书生成技能及询问/回复资料"）一次性加入 100 个 `data_workspace/` 文件，其中属于企业真实资料及派生产物的包括：

- `data_workspace/project_work_data/回复A/企业数据资产清单/outputs/enterprise_data_inventory.json`
- `data_workspace/project_work_data/回复A/企业数据资产清单/outputs/enterprise_data_inventory.md`
- `.../work/text/*.txt`、`.../work/ocr/*.txt`：营业执照、信用中国、裁判文书、执行信息、资质证书、专利证书、软著、奖项等 30 份材料的 OCR 全文
- `data_workspace/project_work_data/回复A/02-数据缺口对照表.md`、`03-对话记录.md`
- `data_workspace/project_bidding_data/中国石油云南销售分公司箱式变压器框架招标响应说明文件.docx`（含企业信息的响应稿）
- `data_workspace/project_work_data/中国石油云南销售分公司箱式变压器框架招标/*`（招标解析与写作模版）

识别到的敏感内容示例：企业全称、统一社会信用代码、法定代表人姓名、注册地址/厂房地址、联系电话、股东结构、近三年财务数据、专利号、业绩合同与联系人手机号。

### 2. 代码内的真实业务数据

`.skills/skills_a/scripts/build_bid_two_volumes.py`、`build_fill_guide.py`、`references/template-spec.md` 中硬编码了真实投标项目的企业名称、法定代表人、统一社会信用代码、财务数据、股东、专利、业绩合同与联系人手机号。本次已全部替换为占位符或 `＿` 待填占位。

### 3. 仓库可见性

- GitHub：`private=false`，`visibility=public`，最近推送时间 2026-12-13T09:29:49Z。**企业数据自 `b8cc410` 起处于公开可访问状态。**
- Gitee 组织仓库 `ncepu-bj/biddocument_generator_agent`：匿名 API 返回 `Not Found Project`，网页返回 403，判定为非公开。
- Gitee 个人仓库 `ma-lichen/biddocument_generator_agent`：同上，匿名不可访问。

## 三、已执行的处理

1. `git rm -r --cached` 移除全部 `data_workspace/project_work_data/**`、`project_bidding_data` 中的响应 docx，以及两个 `__pycache__` 目录；仅保留 `.keep` 占位与 `询问/` 流程说明。
2. 本地原始文件与企业数据目录**未删除**，`enterprise_credit_data` 保持只读，验证仍可正常读取。
3. 重写 `.gitignore`：排除企业资料目录、工作区输出、OCR 结果、生成文件、`.env`、私钥、凭据与测试产物。
4. 新增 `tools/check_git_safety.py`：提交前 / 推送前扫描禁止路径、统一社会信用代码、身份证号、手机号、私钥、API Key；并安装为本地 `pre-commit` 钩子。
5. 清除代码中的真实企业/个人信息，替换为合成占位。

## 四、未解决风险（需人工决策）

1. **历史仍包含企业数据**：本次只从当前 HEAD 移除，`b8cc410` 及之后的历史对象仍含该数据；三个远端的历史同样保留。按要求未使用 `filter-repo` / `filter-branch` / `force push` 重写历史。
2. **GitHub 公开暴露**：建议立即将 `JavaKing84/biddocument_generator_agent` 转为 private，或删除重建；仅清理 HEAD 不能撤回已公开的历史。
3. **Gitee 组织仓库协作影响**：若后续决定清理历史，需要组织管理员协调所有协作者重新克隆。

## 五、后续提交/推送纪律

```bash
python tools/check_git_safety.py --staged     # 提交前
python tools/check_git_safety.py --pre-push   # 推送前
```

任何一次检查不通过即阻断，不推送。

## 八、第三轮复扫结果（2026-12-13）

### 1. 工具与命令

```bash
python tools/check_git_safety.py            # 当前工作树 + 跟踪文件内容
python tools/check_git_safety.py --history-all   # 全历史新增文件（只输出 SHA + 路径）
git ls-files
```

第三轮把 `tools/check_git_safety.py` 扩充为三类规则：

- 路径：企业资料目录、私有目录、`ocr_output/private_index/real_documents`、公章/营业执照/身份证类文件、`*.pfx`；
- 内容：统一社会信用代码、身份证号、手机号、私钥、API Key；
- 历史：`--history-all` 全分支扫描，只输出 `SHA + 路径 + 命中规则`，不打印文件内容；
- 例外：`demo/synthetic/` 且首行含 `SYNTHETIC DEMO DATA` 的文件按合成数据放行。

### 2. 当前工作树

- `git ls-files`：无企业原始文件、无公章、无真实合同、无真实索引；
- 内容扫描：通过（退出码 0）；
- 本轮新增 `demo/synthetic/` 全部标注合成来源，未复制真实资料。

### 3. 全历史扫描（只报路径）

`--history-all` 共命中 **220** 条，分类如下：

| 类型 | 命中数（约） | 代表路径（已脱敏） | 风险 |
|---|---|---|---|
| `__pycache__/*.pyc` | 21 | `.skills/.../scripts/__pycache__/*` | 低（构建产物，但不应入库） |
| 真实招标/响应文档（`tests/input/*.docx`） | 9 | `tests/input/…招标要求与响应格式.docx` | 中（含项目名称，可能含企业信息） |
| 业务工作区产物（`data_workspace/project_work_data/*`） | 约 150 | `…/生成结果/…`、`…/00_数据上下文.json` | **高**（含企业信息与生成标书） |
| 企业资料目录占位/说明（`data_workspace/enterprise_credit_data/*`） | 约 40 | `…/数据准备说明.md`、`…/.keep` | 中（目录结构暴露，内容多为说明） |

关键提交：`bc8f71c`（初始导入）、`c7d0bc7`（企业目录说明）、`4b4ac15`、`9aee0c0`（生成标书）、`e1397ea`（真实招标文档）。

### 4. 处置状态

| 项 | 状态 |
|---|---|
| 本地原始资料 | 完整保留，未删除、未修改 |
| 远端历史重写 | **未执行**（需授权） |
| GitHub 推送 | **暂停**（仓库 public 且历史含企业数据；若继续推送不会新增敏感内容，但暴露面已存在） |
| Gitee A/B 推送 | 允许（私有仓库，且新提交不含企业数据） |
| 客户/老师通知 | 建议由项目负责人执行，附本报告第二、八节 |

### 5. 建议（待授权后执行）

1. 将 GitHub 仓库转为 private（最小动作，立即降低暴露面）；
2. 如需彻底清理：`git filter-repo --invert-paths --path data_workspace --path tests/input`，三个远端统一重写并强制推送；
3. 重写前先做全量镜像备份，并通知所有协作者重新克隆；
4. 清理后重新执行 `--history-all`，确认命中归零。
