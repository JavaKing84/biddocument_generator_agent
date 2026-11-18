# .skills —— 可移植的 Agent Skills

本目录按通用 agent-skill 布局存放技能，**自包含、不依赖本仓库路径**，可直接拷到其他 AI 工具里用。

```text
.skills/
└── <skill-name>/
    ├── SKILL.md            # 必需：YAML front matter(name/description) + 完整指令
    ├── scripts/            # 可选：可执行脚本（纯标准库 + 明确依赖）
    └── references/         # 可选：规范、示例、对照表
```

## 现有技能

| 技能 | 作用 | 依赖 |
|---|---|---|
| `bid-response-format-parser` | 把招标方的「投标文件响应格式 docx」解析成 `标书写作要求模版.md` + `.json`（章节结构、待填槽位、附件清单、废标风险、待确认项） | Python 3.9+ / `python-docx` |
| `bid-document-generator` | 端到端生成投标文件：招标文件解析（含 OCR 与正本判定）→ 招标书详细目录 → 企业数据七步识别 → 数据关卡 → 生成与缺失清单；含归档规则与工作空间自检 | Python 3.9+（标准库）/ Windows OCR（可选） |

## 在其他工具里使用

| 工具 | 用法 |
|---|---|
| Claude Code | 复制到项目 `.claude/skills/`（或用户级 `~/.claude/skills/`），重启会话后自动出现在技能列表 |
| Cursor / Windsurf / 其他支持 skills 的工具 | 复制到其约定的 skills 目录；不支持时直接把 `SKILL.md` 内容作为规则/系统提示词附录 |
| 自研 Agent / 工作流 | 把 `SKILL.md` 注入 system 或 developer message；把 `scripts/*.py` 挂成工具，`references/*` 按需检索 |
| 打包分发 | `zip -r bid-response-format-parser.zip .skills/bid-response-format-parser` 即可整体带走 |

## 维护约定

1. 一个技能只做一件事；`description` 里写全触发词（用户会怎么描述这个需求）。
2. 脚本入参用相对路径或命令行参数，**不写死本机绝对路径**。
3. 新增/修改技能后，用其自带校验脚本跑一遍（本仓库的解析技能有 `scripts/check_output.py`）。
4. `references/` 里的示例只用于对齐质量，禁止让模型照抄到别的项目。
