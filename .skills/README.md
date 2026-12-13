# .skills —— 可移植的 Agent Skills

本目录按通用 agent-skill 布局存放技能，**自包含、不依赖本仓库路径**，可直接拷到其他 AI 工具里用。

```text
.skills/
└── <skill-name>/
    ├── SKILL.md            # 必需：YAML front matter(name/description) + 完整指令
    ├── scripts/            # 可选：可执行脚本（纯标准库优先 + 明确依赖）
    ├── references/         # 可选：规范、方法、对照表
    └── examples/           # 可选：合成示例数据
```

## 现有技能

| 技能 | 作用 | 依赖 |
|---|---|---|
| `bid-writing-suite` | 投标文件全流程：招标解析 → 评分矩阵 → 竞争优势 → 企业资料匹配 → 逐章生成 → 合规与质量质检 → Word 交付 | Python 3.9+；`python-docx`、`openpyxl`、`pypdf`、`PyYAML`、`PyMuPDF`（OCR 可选） |

## 历史技能（已合并，不再维护）

`bid-writing-guide`、`bid-document-generator`、`bid-response-format-parser`、`skills_a` 四个早期技能的内容已并入 `bid-writing-suite`，目录已移除；如需回溯，查阅 Git 历史（提交 `2da5218` 之前）。其中 `skills_a` 是一次性项目生成脚本，含真实业务数据，已按安全要求清除并放弃维护。

## 在其他工具里使用

| 工具 | 用法 |
|---|---|
| Claude Code | 复制到项目 `.claude/skills/`（或用户级 `~/.claude/skills/`），重启会话后自动出现在技能列表 |
| Cursor / Windsurf / 其他支持 skills 的工具 | 复制到其约定的 skills 目录；不支持时直接把 `SKILL.md` 内容作为规则/系统提示词附录 |
| 自研 Agent / 工作流 | 把 `SKILL.md` 注入 system 或 developer message；把 `scripts/*.py` 挂成工具，`references/*` 按需检索 |
| 打包分发 | `zip -r bid-writing-suite.zip .skills/bid-writing-suite` 即可整体带走 |

## 维护约定

1. 一个技能只做一件事；`description` 里写清"做什么 + 何时用"，以用户会怎么描述这个需求为准。
2. 脚本入参用相对路径或命令行参数，**不写死本机绝对路径**。
3. 新增专业知识放 `references/`，新增可执行能力放 `scripts/`，新增示例数据放 `examples/`，不往 `SKILL.md` 里堆细节。
4. 修改脚本后运行 `python scripts/self_test.py` 与 `tests/` 下的回归测试。
5. `references/` 与 `examples/` 里只能放合成数据，禁止放入真实企业资料。
