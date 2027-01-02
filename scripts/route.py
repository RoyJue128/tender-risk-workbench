#!/usr/bin/env python3
"""GitHub 研发内部自动接棒路由：根据刚发生的 PR 事件，确定下一棒是谁。

纯 GitHub / Git 确定性脚本，不调用 AI，不查飞书。
飞书侧的「业务确认巡检」由 req-pending.py 负责，两套机制解耦：
  - 飞书巡检：业务平台 → 研发仓库（G1 需求确认、后续 G5 业务验收）
  - 本脚本：  研发内部各阶段接棒（G1 合并 → G2/G3 → T01 契约 → T02/T03/T04 并行 → T05 集成 → G5/G6；PR 打开 → G4 独立评审；CI 失败 → 自动修复）

用法：
  ./scripts/route.py --pr 9 --event merged
  ./scripts/route.py --branch feat/tnd-101-t02 --event opened --files backend/app/review.py

输出 JSON：包含 req_id、stage、tasks（[{bot, action, instruction}]），
以及便捷字段 next_bot、action、instruction（首条任务；无任务时 next_bot 为 null）。
各 Bot 被 GitHub 事件唤醒后，只处理 tasks 中 bot 等于自己的任务；不在列表内则直接跳过。
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

ARCHITECT = "标书-系统架构师"
DEV = "标书-研发工程师"
REVIEWER = "标书-测试与审查官"
OPS = "标书-发布运维官"


def run_cmd(cmd: list[str], *, cwd: Path = REPO_ROOT) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=60, check=False)
    return proc.returncode, proc.stdout, proc.stderr


def load_pr(pr_number: int) -> tuple[str, list[str], bool]:
    rc, out, err = run_cmd([
        "gh", "pr", "view", str(pr_number),
        "--json", "headRefName,files,isDraft",
    ])
    if rc != 0:
        raise RuntimeError(f"gh pr view #{pr_number} 失败：{err.strip()[:200]}")
    data = json.loads(out)
    branch = data.get("headRefName") or ""
    files = [f["path"] for f in (data.get("files") or []) if f.get("path")]
    return branch, files, bool(data.get("isDraft"))


def known_req_ids(root: Path = REPO_ROOT) -> list[str]:
    sdlc_dir = root / "docs" / "sdlc"
    if not sdlc_dir.is_dir():
        return []
    return sorted(p.name for p in sdlc_dir.iterdir() if p.is_dir())


def extract_req_id(branch: str, files: list[str], root: Path = REPO_ROOT) -> str | None:
    for f in files:
        m = re.match(r"^docs/sdlc/([A-Za-z0-9][A-Za-z0-9_-]*)/", f)
        if m:
            return m.group(1)

    existing = {re.sub(r"[^a-z0-9]", "", rid.lower()): rid for rid in known_req_ids(root)}
    for f in files:
        m = re.match(r"^(?:contracts|evals)/([A-Za-z0-9_-]+)/", f)
        if m:
            key = re.sub(r"[^a-z0-9]", "", m.group(1).lower())
            if key in existing:
                return existing[key]
            m2 = re.match(r"^([a-zA-Z]+)(\d+)$", key)
            return f"{m2.group(1).upper()}-{m2.group(2)}" if m2 else m.group(1).upper()
        m_os = re.match(r"^openspec/changes/[^/]*?([a-zA-Z]+-\d+)", f)
        if m_os:
            return m_os.group(1).upper()

    m_br = re.search(r"([a-zA-Z]+-\d+)", branch)
    if m_br:
        return m_br.group(1).upper()
    return None


def slug_of(req_id: str) -> str:
    return re.sub(r"[^a-z0-9]", "", req_id.lower())


def classify(req_id: str | None, branch: str, files: list[str]) -> str:
    if not req_id:
        return "non-sdlc"
    prefix = f"docs/sdlc/{req_id}/"
    fset = set(files)
    has_req = f"{prefix}01-requirement.md" in fset
    has_dec = f"{prefix}decisions.md" in fset
    has_spec = f"{prefix}02-spec.md" in fset or any(f.startswith("openspec/changes/") for f in files)
    has_tasks = f"{prefix}03-tasks.md" in fset
    has_contract = any(f.startswith("contracts/") for f in files)
    has_backend = any(f.startswith("backend/") for f in files)
    has_frontend = any(f.startswith("frontend/") for f in files)
    has_eval = any(f.startswith("evals/") for f in files)
    has_t05 = any(f.startswith(f"{prefix}evidence/T05/") for f in files) or (
        not has_req and f"{prefix}04-implementation.md" in fset and f"{prefix}05-pr.md" in fset
    )
    has_release = f"{prefix}07-release.md" in fset or f"{prefix}06-uat.md" in fset
    has_retro = f"{prefix}08-retro.md" in fset

    if has_t05 or re.search(r"(^|[-_/])t05($|[-_/])", branch.lower()):
        return "t05-integration"
    if has_contract and not (has_backend or has_frontend or has_eval):
        return "t01-contract"
    if has_backend or has_frontend:
        return "code"
    if has_eval:
        return "eval"
    if has_req and has_dec and not any(f.startswith("openspec/changes/") for f in files):
        return "g1"
    if (has_spec or has_tasks) and not has_req:
        return "g2-g3"
    if has_release and not has_req and not has_spec:
        return "g5-release"
    if has_retro and not has_req and not has_spec:
        return "g6-retro"
    return "non-sdlc"


def parallel_tracks_status(req_id: str, extra_files: list[str] | None = None) -> dict[str, bool]:
    """基于 origin/main（纯本地 Git）检查 T01 冻结后 T02/T03/T04 是否均已合入且 T05 尚未完成。"""
    slug = slug_of(req_id)
    run_cmd(["git", "fetch", "-q", "origin", "main"])
    rc, tree_out, _ = run_cmd(["git", "ls-tree", "-r", "--name-only", "origin/main"])
    tree_files = set(tree_out.splitlines()) if rc == 0 else set()
    if extra_files:
        tree_files.update(extra_files)

    has_t05 = any(p.startswith(f"docs/sdlc/{req_id}/evidence/T05/") for p in tree_files)
    t04_done = any(p.startswith(f"evals/{slug}/") for p in tree_files)

    rc_c, sha_out, _ = run_cmd([
        "git", "log", "--diff-filter=A", "--format=%H", "-n", "1", "origin/main", "--", f"contracts/{slug}",
    ])
    contract_sha = sha_out.strip() if rc_c == 0 else ""
    post_files: set[str] = set(extra_files or [])
    if contract_sha:
        rc_l, log_out, _ = run_cmd(["git", "log", "--name-only", "--format=", f"{contract_sha}..origin/main"])
        if rc_l == 0:
            post_files.update(line for line in log_out.splitlines() if line.strip())

    t02_done = any(p.startswith("backend/") for p in post_files)
    t03_done = any(p.startswith("frontend/") for p in post_files)
    return {
        "t01": bool(contract_sha) or any(p.startswith(f"contracts/{slug}/") for p in tree_files),
        "t02": t02_done,
        "t03": t03_done,
        "t04": t04_done,
        "t05_exists": has_t05,
    }


def compute_route(
    *,
    event: str,
    branch: str,
    files: list[str],
    pr: int | None = None,
    is_draft: bool = False,
    tracks_override: dict[str, bool] | None = None,
) -> dict:
    req_id = extract_req_id(branch, files)
    stage = classify(req_id, branch, files)
    pr_tag = f"PR #{pr}" if pr is not None else f"分支 {branch}"
    tasks: list[dict[str, str]] = []
    note = ""

    if stage == "non-sdlc" or not req_id:
        note = f"{pr_tag} 不属于业务需求阶段变更，无需自动接棒。"
    elif event == "opened":
        if is_draft:
            note = f"{pr_tag} 为草稿 PR，暂不触发评审。"
        elif stage in ("t01-contract", "code", "t05-integration"):
            tasks.append({
                "bot": REVIEWER,
                "action": "g4-review",
                "instruction": (
                    f"{req_id} 的 {pr_tag}（{branch}）已打开。请执行 G4 独立代码审查（全程只读，不改代码、不合并）："
                    f"对照 docs/sdlc/{req_id}/02-spec.md、03-tasks.md 核查路径边界、业务规则、隔离与安全、测试及 CI，"
                    "按 Blocker/Major/Minor 在 PR 评论给出审查结论，并更新审查证据。"
                ),
            })
        elif stage == "eval":
            note = f"{pr_tag} 属于评测集（evals/），按写审分离原则不触发测试与审查官自审，由项目负责人直接审阅合并。"
        else:
            note = f"{pr_tag}（{stage}）打开时无需自动接棒，待项目负责人评审合并。"
    elif event == "ci_failed":
        if stage in ("t01-contract", "code", "t05-integration"):
            tasks.append({
                "bot": DEV,
                "action": "fix-ci",
                "instruction": (
                    f"{req_id} 的 {pr_tag}（{branch}）CI 失败。按 AGENTS.md 在对应 worktree 排查并修复，"
                    "自动修复最多重试 2 次；禁止删测试或弱化门禁，超限立即停下汇报。"
                ),
            })
        elif stage == "eval":
            tasks.append({
                "bot": REVIEWER,
                "action": "fix-ci",
                "instruction": (
                    f"{req_id} 的评测 {pr_tag}（{branch}）CI 失败。按 AGENTS.md 在对应 worktree 修复，"
                    "最多重试 2 次，超限停下汇报。"
                ),
            })
        else:
            note = f"{pr_tag}（{stage}）CI 失败，由对应文档作者或负责人处理。"
    elif event == "merged":
        slug = slug_of(req_id)
        if stage == "g1":
            tasks.append({
                "bot": ARCHITECT,
                "action": "g2-g3",
                "instruction": (
                    f"{req_id} 的 G1 证据包（{pr_tag}）已合入 main。请先核实 docs/sdlc/{req_id}/decisions.md "
                    f"已有 G1 通过登记且 02-spec.md 仍为模板，然后新建独立 worktree 起草 OpenSpec 变更、"
                    f"02-spec.md 与 03-tasks.md 并提 PR（可顺手运行 ./scripts/req-status.py {req_id} 规格中 "
                    "同步飞书进度，同步失败不阻断工程流程）。"
                ),
            })
        elif stage == "g2-g3":
            tasks.append({
                "bot": DEV,
                "action": "t01-contract",
                "instruction": (
                    f"{req_id} 的 G2 规格与 G3 任务（{pr_tag}）已合入 main。请按 docs/sdlc/{req_id}/02-spec.md "
                    f"与 03-tasks.md 在独立 worktree 先行实现 T01 接口契约（contracts/{slug}/），"
                    f"运行契约校验并提 PR（可顺手运行 ./scripts/req-status.py {req_id} 开发中 同步飞书进度）。"
                ),
            })
        elif stage == "t01-contract":
            tasks.append({
                "bot": DEV,
                "action": "t02-t03-parallel",
                "instruction": (
                    f"{req_id} 的 T01 接口契约（{pr_tag}）已冻结合入 main。请按 docs/sdlc/{req_id}/03-tasks.md "
                    "开两个独立 worktree 并行实现 T02 后端（backend/）与 T03 前端（frontend/），"
                    "严守各自允许路径与必检命令，分别提 PR，不要合入 main。"
                ),
            })
            tasks.append({
                "bot": REVIEWER,
                "action": "t04-eval",
                "instruction": (
                    f"{req_id} 的 T01 接口契约（{pr_tag}）已冻结合入 main。请按 docs/sdlc/{req_id}/03-tasks.md "
                    f"在独立 worktree 实现 T04 评测集（evals/{slug}/，含合成夹具、独立评分器与对抗故障集），"
                    "跑通自测后提 PR。"
                ),
            })
        elif stage in ("code", "eval"):
            st = tracks_override if tracks_override is not None else parallel_tracks_status(req_id, files)
            if st["t05_exists"]:
                note = f"{req_id} 已有 T05 集成证据，不重复触发 T05。"
            elif st["t02"] and st["t03"] and st["t04"]:
                tasks.append({
                    "bot": DEV,
                    "action": "t05-integration",
                    "instruction": (
                        f"{req_id} 的 T02（后端）、T03（前端）、T04（评测）均已合入 main。"
                        f"请按 docs/sdlc/{req_id}/03-tasks.md 在独立 worktree 执行 T05 集成验收与恢复演练，"
                        f"归档至 docs/sdlc/{req_id}/evidence/T05/，更新 04-implementation.md 与 00-index.md 后提 PR。"
                    ),
                })
            else:
                missing = [k.upper() for k in ("t02", "t03", "t04") if not st[k]]
                note = f"{req_id} 并行任务尚未全部合入 main（待合入：{', '.join(missing)}），暂不触发 T05 集成。"
        elif stage == "t05-integration":
            tasks.append({
                "bot": OPS,
                "action": "g5-release-prep",
                "instruction": (
                    f"{req_id} 的 T05 集成验收（{pr_tag}）已合入 main。请按 docs/sdlc/{req_id}/02-spec.md "
                    "准备本机/预发候选版本与隔离回滚演练，起草 06-uat.md（人类实测与签认区留空）与 07-release.md "
                    f"并提 PR（可顺手运行 ./scripts/req-status.py {req_id} 验收中 同步飞书进度），通知负责人人工 UAT。"
                ),
            })
        elif stage == "g5-release":
            tasks.append({
                "bot": OPS,
                "action": "g6-retro",
                "instruction": (
                    f"{req_id} 的 G5 发布记录（{pr_tag}）已合入 main。观察期结束后，按框架 metrics/definitions.md "
                    f"统计六项指标（缺基线记 N/A），归档 OpenSpec 变更并起草 docs/sdlc/{req_id}/08-retro.md 提 PR。"
                ),
            })
        else:
            note = f"{pr_tag}（{stage}）已合入，流程收尾完成，无需继续接棒。"

    primary = tasks[0] if tasks else {"bot": None, "action": None, "instruction": note or "无需自动接棒。"}
    return {
        "event": event,
        "pr": pr,
        "branch": branch,
        "req_id": req_id,
        "stage": stage,
        "next_bot": primary["bot"],
        "action": primary["action"],
        "instruction": primary["instruction"],
        "tasks": tasks,
        "note": note,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="GitHub 研发内部自动接棒路由（纯 GitHub/Git，不查飞书）")
    parser.add_argument("--event", required=True, choices=("merged", "opened", "ci_failed"))
    parser.add_argument("--pr", type=int, help="PR 编号（自动用 gh pr view 读取分支与变更文件）")
    parser.add_argument("--branch", help="源分支名（不传 --pr 时必填）")
    parser.add_argument("--files", default="", help="逗号分隔的变更文件路径（不传 --pr 时使用）")
    parser.add_argument("--draft", action="store_true", help="模拟草稿 PR（离线测试用）")
    parser.add_argument("--bot", help="只筛选指派给该 Bot 的任务；若不匹配则退出码 0 并在 matched=false 中标明")
    args = parser.parse_args()

    if args.pr is not None:
        branch, files, is_draft = load_pr(args.pr)
    else:
        if not args.branch:
            parser.error("未传 --pr 时必须传 --branch")
        branch = args.branch
        files = [f.strip() for f in args.files.split(",") if f.strip()]
        is_draft = args.draft

    result = compute_route(event=args.event, branch=branch, files=files, pr=args.pr, is_draft=is_draft)
    if args.bot:
        mine = [t for t in result["tasks"] if t["bot"] == args.bot]
        result["for_bot"] = args.bot
        result["matched"] = bool(mine)
        result["my_tasks"] = mine

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        sys.exit(1)
