#!/usr/bin/env python3
"""Git 提交/推送前的企业数据安全检查。

用途：
  在 `git commit` 或 `git push` 之前运行，拦截企业真实数据、凭据、
  大体积业务文件进入版本库。纯标准库实现，无需安装依赖。

用法：
  python tools/check_git_safety.py                # 检查工作树索引 + 即将提交的差异
  python tools/check_git_safety.py --staged       # 只检查暂存区（pre-commit 用）
  python tools/check_git_safety.py --pre-push     # 检查本次推送范围（pre-push 用）
  python tools/check_git_safety.py --history 50   # 额外抽查最近 50 个提交的文件名

退出码：
  0 通过；1 发现问题（阻断提交/推送）。

安装为钩子（本地执行一次即可）：
  cp tools/check_git_safety.py .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys

# 禁止入库的路径模式（相对仓库根）
FORBIDDEN_PATH_PATTERNS = [
    r"^data_workspace/enterprise_credit_data/(?!\.keep$).*[^/]$",   # 企业原始资料
    r"^data_workspace/project_work_data/(?!\.keep$).*[^/]$",    # 工作区输出（含企业数据派生）
    r"^data_workspace/upload_temp/(?!\.keep$).*[^/]$",          # 临时上传
    r"^data_workspace/project_bidding_data/(?!\.keep$|询问/).*[^/]$",
    r"^enterprise_credit_data(/|$)",                              # 仓库旁的私有资料目录
    r"(^|/)enterprise_data(/|$)",
    r"(^|/)private_data(/|$)",
    r"(^|/)customer_data(/|$)",
    r"(^|/)(ocr_output|extracted_private|private_index|real_documents)(/|$)",
    r"(^|/)(企业公章|公章|电子印章|营业执照|开户许可证|法人身份证|身份证正反面)[^/]*\.(png|jpg|jpeg|bmp|pdf|docx)$",
    r"(^|/)(seal|stamp|chop)[^/]*\.(png|jpg|jpeg|bmp|pdf)$",
    r"(^|/)(enterprise_data_inventory\.[^/]+|evidence_review\.json)$",
    r"(^|/)\.env($|\.)",
    r"(^|/)\.envrc$",
    r"\.(key|pem|p12|jks|pfx)$",
    r"(^|/)(id_rsa|id_ed25519|credentials?|\.netrc|\.npmrc|\.pypirc)$",
    r"\.(docx|doc|pdf|xlsx|xls|zip|rar|7z|wps)$",               # 业务文档二进制
    r"(^|/)__pycache__/",
    r"\.pyc$",
]

# 合成演示数据豁免：路径与文件首行均带标记才放行
SYNTHETIC_PREFIX = "demo/synthetic/"
SYNTHETIC_MARK = "SYNTHETIC DEMO DATA"

# 禁止入库的内容特征（会扫描文本差异）
FORBIDDEN_CONTENT_PATTERNS = [
    (r"统一社会信用代码[:：\s]*[0-9A-HJ-NPQRTUWXY]{18}", "疑似统一社会信用代码"),
    (r"(?<![0-9])[1-9]\d{5}(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx](?![0-9])",
     "疑似身份证号"),
    (r"(?<![0-9])1[3-9]\d{9}(?![0-9])", "疑似手机号"),
    (r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", "私钥"),
    (r"(?i)(api[_-]?key|secret[_-]?key|access[_-]?token)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}",
     "疑似 API Key / Token"),
]

TEXT_SUFFIXES = (
    ".md", ".txt", ".json", ".yaml", ".yml", ".py", ".ps1", ".sh",
    ".toml", ".ini", ".cfg", ".csv", ".html", ".js", ".ts",
)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], check=False, capture_output=True, text=True
    ).stdout


def is_text_path(path: str) -> bool:
    return path.lower().endswith(TEXT_SUFFIXES)


def is_synthetic(path: str) -> bool:
    """路径与首行都明确标注合成演示数据，才允许放宽内容扫描。"""
    if not path.startswith(SYNTHETIC_PREFIX):
        return False
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return SYNTHETIC_MARK in fh.read(2000)
    except OSError:
        return False


def check_paths(paths: list[str]) -> list[str]:
    problems: list[str] = []
    compiled = [re.compile(p) for p in FORBIDDEN_PATH_PATTERNS]
    for path in paths:
        if path.startswith(SYNTHETIC_PREFIX):
            continue
        for rx in compiled:
            if rx.search(path):
                problems.append(f"[路径] 禁止入库：{path}（命中 {rx.pattern}）")
                break
    return problems


def check_content(paths: list[str]) -> list[str]:
    problems: list[str] = []
    compiled = [(re.compile(p), msg) for p, msg in FORBIDDEN_CONTENT_PATTERNS]
    for path in paths:
        if not is_text_path(path):
            continue
        if is_synthetic(path):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                text = fh.read()
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            for rx, msg in compiled:
                if rx.search(line):
                    problems.append(f"[内容] {path}:{line_no} {msg}")
    return problems


def staged_files() -> list[str]:
    out = git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
    return [p for p in out.splitlines() if p.strip()]


def tracked_files() -> list[str]:
    out = git("ls-files")
    return [p for p in out.splitlines() if p.strip()]


def push_range_files() -> list[str]:
    upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}").strip()
    if not upstream or upstream == "@{u}":
        return staged_files()
    out = git("diff", "--name-only", "--diff-filter=ACMR", f"{upstream}..HEAD")
    return [p for p in out.splitlines() if p.strip()]


def history_files(limit: int) -> list[str]:
    out = git("log", f"-{limit}", "--pretty=format:", "--name-only", "--diff-filter=A")
    return [p for p in out.splitlines() if p.strip()]


def history_all_risks() -> list[str]:
    """全历史扫描：只输出 提交SHA + 路径 + 命中规则，不输出文件内容。"""
    out = git("log", "--all", "--pretty=format:@@%H", "--name-only", "--diff-filter=A")
    problems: list[str] = []
    sha = ""
    compiled = [re.compile(p) for p in FORBIDDEN_PATH_PATTERNS]
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("@@"):
            sha = line[2:12]
            continue
        if line.startswith(SYNTHETIC_PREFIX):
            continue
        for rx in compiled:
            if rx.search(line):
                problems.append(f"[历史] {sha} 曾加入：{line}（命中 {rx.pattern}）")
                break
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Git 企业数据安全检查")
    parser.add_argument("--staged", action="store_true", help="只检查暂存区")
    parser.add_argument("--pre-push", action="store_true", help="检查本次推送范围")
    parser.add_argument("--history", type=int, default=0, help="额外抽查最近 N 个提交新增的文件")
    parser.add_argument("--history-all", action="store_true", help="全历史扫描（只报 SHA+路径）")
    args = parser.parse_args()

    problems: list[str] = []

    if args.pre_push:
        target = push_range_files()
        problems += check_paths(target)
        problems += check_content([p for p in target if p])
    elif args.staged:
        problems += check_paths(staged_files())
    else:
        tracked = tracked_files()
        problems += check_paths(tracked)
        # 内容检查只针对版本库中存在的文本文件，跳过超长文件
        candidates = [
            p for p in tracked
            if is_text_path(p) and not p.startswith(("docs/", "tests/fixtures/"))
        ]
        problems += check_content(candidates)

    if args.history:
        problems += check_paths(history_files(args.history))
    if args.history_all:
        problems += history_all_risks()

    if problems:
        print("企业数据安全检查未通过：", file=sys.stderr)
        for item in problems:
            print("  - " + item, file=sys.stderr)
        print("\n处理建议：从索引移除（git rm --cached <路径>）、加入 .gitignore，"
              "并确认企业原始文件仍保留在本地。", file=sys.stderr)
        return 1

    print("企业数据安全检查通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
