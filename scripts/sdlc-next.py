#!/usr/bin/env python3
"""自动接棒巡检：判断某个阶段有没有「上一棒已完成、下一棒还没人认领」的工作。

用法：
    ./scripts/sdlc-next.py g2       # 系统架构师：G1 已通过，待做 G2 规格与 G3 任务
    ./scripts/sdlc-next.py dev      # 研发工程师：G2/G3 已合并，待实现
    ./scripts/sdlc-next.py review   # 测试与审查官：有代码 PR 打开，待独立评审（G4）

供 Orca 自动化做前置检查：有待办时逐行打印需求编号或 PR 编号并退出 0（唤醒 Bot），
没有待办或读取失败时退出 1（跳过本轮，不调用 AI）；未配置时退出 2。
只读，不修改任何数据。认领方式：
    g2     Bot 开工先运行 req-status.py <编号> 规格中
    dev    Bot 开工先运行 req-status.py <编号> 开发中
    review Bot 开工先给 PR 加标签 g4-review
规则以 origin/main 上已合并的内容为准，不看本地未提交的改动。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from reqsource import Blocked, Failed, lark, load_conf, run, single

REPO_ROOT = Path(__file__).resolve().parent.parent
REVIEW_LABEL = "g4-review"
CODE_PREFIXES = ("backend/", "frontend/")


def git(*args: str) -> str:
    proc = subprocess.run(["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True,
                          timeout=60, check=False)
    if proc.returncode != 0:
        raise Failed(f"git {' '.join(args)} 失败：{proc.stderr.strip()[:200]}")
    return proc.stdout


def main_file(path: str) -> str:
    """读取 origin/main 上的文件内容，不存在时返回空串。"""
    proc = subprocess.run(["git", "-C", str(REPO_ROOT), "show", f"origin/main:{path}"],
                          capture_output=True, text=True, timeout=30, check=False)
    return proc.stdout if proc.returncode == 0 else ""


def table_has_rows(text: str) -> bool:
    """Markdown 表格在分隔行之后是否至少有一行非空内容。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("|---"):
            for row in lines[i + 1:]:
                if not row.startswith("|"):
                    break
                if row.replace("|", "").strip():
                    return True
    return False


def g1_passed(req_id: str) -> bool:
    text = main_file(f"docs/sdlc/{req_id}/decisions.md")
    return any("G1 需求确认" in line and "通过：" in line for line in text.splitlines())


def spec_done(req_id: str) -> bool:
    spec = main_file(f"docs/sdlc/{req_id}/02-spec.md")
    tasks = main_file(f"docs/sdlc/{req_id}/03-tasks.md")
    return bool(re.search(r"AC-0?1\b", spec)) and table_has_rows(tasks)


def records_in(conf: dict[str, str], status: str) -> list[dict]:
    flt = json.dumps({"logic": "and", "conditions": [["状态", "intersects", [status]]]}, ensure_ascii=False)
    data = lark(conf, "user", "+record-list", "--filter-json", flt,
                "--field-id", "需求编号", "--field-id", "状态", "--field-id", "G1 通过时间",
                "--limit", "200", "--format", "json")
    fields = data.get("fields") or []
    return [dict(zip(fields, row)) for row in data.get("data") or []]


def pending_g2(conf: dict[str, str]) -> list[str]:
    out = []
    for rec in records_in(conf, "需求已确认"):
        req_id = single(rec.get("需求编号"))
        if req_id and single(rec.get("G1 通过时间")) and g1_passed(req_id) and not spec_done(req_id):
            out.append(req_id)
    return out


def pending_dev(conf: dict[str, str]) -> list[str]:
    out = []
    for rec in records_in(conf, "规格中"):
        req_id = single(rec.get("需求编号"))
        if req_id and g1_passed(req_id) and spec_done(req_id):
            out.append(req_id)
    return out


def pending_review() -> list[str]:
    proc = subprocess.run(
        ["gh", "pr", "list", "--state", "open", "--limit", "50", "--json", "number,labels,files,isDraft"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=60, check=False)
    if proc.returncode != 0:
        raise Failed(f"gh pr list 失败：{proc.stderr.strip()[:200]}")
    out = []
    for pr in json.loads(proc.stdout or "[]"):
        labels = {lb.get("name") for lb in pr.get("labels") or []}
        touches_code = any((f.get("path") or "").startswith(CODE_PREFIXES) for f in pr.get("files") or [])
        if touches_code and not pr.get("isDraft") and REVIEW_LABEL not in labels:
            out.append(str(pr["number"]))
    return out


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in ("g2", "dev", "review"):
        raise Blocked("用法：sdlc-next.py g2|dev|review")
    stage = sys.argv[1]
    git("fetch", "-q", "origin", "main")
    if stage == "review":
        pending = pending_review()
    else:
        conf = load_conf()
        pending = pending_g2(conf) if stage == "g2" else pending_dev(conf)
    if not pending:
        print(f"[{stage}] 没有待接棒的工作。")
        sys.exit(1)
    for item in pending:
        print(item)


if __name__ == "__main__":
    run(main)
