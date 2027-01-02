#!/usr/bin/env python3
"""核验业务方在飞书需求池的确认记录，并生成人工确认台账行。

用法：
    ./scripts/req-confirm.py <需求编号> --version 0.2.0 --risk 中 [--apply]

规则（对应框架 1.0.1「在平台上决定，台账登记平台记录」）：
  1. 取该记录最近一次「状态」变更；只有改为「需求已确认」（结论：通过）或「退回修改」（结论：拒绝）才登记。
  2. 该次变更的操作人必须在本机配置 REQ_APPROVERS 名单内，且不是 Agent 写回用的应用身份 REQ_BOT_OPERATOR。
  3. 确认之前必须先有一次「待确认」提交；确认之后摘要或文档链接若被改过，视为确认失效。
不带 --apply 只打印台账行；带 --apply 写入 docs/sdlc/<需求编号>/decisions.md（同一平台记录不重复登记），
结论为通过时再以应用身份回写飞书「G1 通过时间」（交付周期起点，也是 req-pending.py 的已处理标记）。
退出码：0 成功；1 未确认、确认无效或平台失败；2 参数错误或未配置。
"""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from reqsource import Blocked, Failed, check_id, find_record, history, lark, load_conf, run, single

REPO_ROOT = Path(__file__).resolve().parent.parent
TZ = timezone(timedelta(hours=8))
DECIDED = {"需求已确认": "通过", "退回修改": "拒绝"}
CONTENT_FIELDS = {"需求摘要", "需求文档链接"}
G1_TIME_FIELD = "G1 通过时间"
SYNC_RETRIES = 6
SYNC_WAIT_SECONDS = 10


class NotSynced(Failed):
    """平台修改记录尚未同步到最新，可稍后重试。"""
DEFAULT_MODE = "个人先行：自审 + 独立 Agent 辅审，尚无第二位人类审批"
DEFAULT_ROLE = "项目负责人，兼任业务方与产品负责人"

NEW_HEADER = (
    "| 决策号 | 关口与范围 | 版本 | 风险与选项 | 证据路径 | 平台记录 | 人类 A 与实际角色 "
    "| 模式及独立复核 | 结论及理由 | 时间、有效期 | 替代旧号 |"
)
NEW_SEP = "|---|---|---|---|---|---|---|---|---|---|---|"
NEW_INTRO = """人类在其日常使用的平台上作出决定：需求确认与业务验收在需求平台（如改状态、填意见），规格、代码与发布在代码平台（如评审、合并、发布审批）。本台账只登记这些平台记录，不在此处作决定。

每行必须引用可核验的平台记录（链接或记录号、平台版本、操作人、平台时间）。行内容由核验工具从平台读取后生成，或由人类照平台记录登记；禁止 AI 编造、改写或替人操作。平台记录的操作人为 Agent 或应用身份时，不构成人类决定，工具必须拒绝登记。结论限通过、拒绝、待定、撤销。保留时间及偏移量、审批人实际身份和目标版本，更正追加新行并引用旧号。空白不代表同意。

个人先行模式须注明「自审 + 独立 Agent 辅审，尚无第二位人类审批」，注明实际兼任、辅审会话及状态。不得补造独立人审。"""


def status_change(item: dict) -> tuple[str, str] | None:
    for change in item.get("field_changes") or []:
        if change.get("field_name") == "状态":
            return single(change.get("before")), single(change.get("after"))
    return None


def touches_content(item: dict) -> bool:
    return any(c.get("field_name") in CONTENT_FIELDS for c in item.get("field_changes") or [])


def value_at(events: list[dict], field: str, rev: int) -> str:
    """取某字段在指定 rev（含）时的值；events 已按 rev 降序排列。"""
    for item in events:
        if item.get("rev", 0) > rev:
            continue
        for change in item.get("field_changes") or []:
            if change.get("field_name") == field:
                return single(change.get("after"))
    return ""


def cell(text: str) -> str:
    return str(text).replace("|", "／").replace("\n", " ").strip()


def build_row(args, req_id: str, record_id: str, record: dict, event: dict, before: str, after: str,
              decision_id: str) -> str:
    when = datetime.fromtimestamp(int(event["create_time"]), TZ).isoformat(timespec="seconds")
    opinion = single(record.get("确认意见")) or "未填写意见"
    verdict = DECIDED[after]
    platform = (f"飞书研发需求池 记录 {record_id} rev {event['rev']}："
                f"状态「{before}」→「{after}」，操作人 {event.get('operator')}")
    reason = f"{verdict}：业务方在需求平台将状态改为「{after}」；意见：{opinion}"
    cells = [
        decision_id, f"{args.gate} 需求确认（{req_id}）", args.version, args.risk,
        f"`docs/sdlc/{req_id}/{args.evidence}`", platform,
        f"{event.get('operator')}（{args.role}）", args.mode, reason,
        f"{when}；{args.validity}", args.supersedes,
    ]
    return "| " + " | ".join(cell(c) for c in cells) + " |"


def next_decision_id(text: str) -> str:
    nums = [int(n) for n in re.findall(r"\|\s*DEC-(\d+)\s*\|", text)]
    return f"DEC-{(max(nums) + 1) if nums else 1:03d}"


def upgrade_if_old(text: str) -> str:
    """把 1.0.0 的空台账升级为 1.0.1 格式；已有内容的旧台账不自动迁移。"""
    if "| 平台记录 |" in text:
        return text
    lines = text.splitlines()
    header_idx = next((i for i, line in enumerate(lines) if line.startswith("| 决策号")), None)
    if header_idx is None:
        raise Blocked("台账中找不到表头，请人工检查。")
    body = [line for line in lines[header_idx + 2:] if line.startswith("|")]
    if any(line.replace("|", "").strip() for line in body):
        raise Blocked("台账为 1.0.0 格式且已有登记内容，请项目负责人人工迁移后重试。")
    marker = lines[0] if lines and lines[0].startswith("<!--") else None
    title = next((line for line in lines if line.startswith("# ")), "# 人工确认台账")
    tail = [line for line in lines[header_idx + 2:] if line.startswith("紧急例外")]
    parts = ([marker] if marker else []) + [title, "", NEW_INTRO, "", NEW_HEADER, NEW_SEP, ""]
    parts += tail
    return "\n".join(parts) + "\n"


def apply_row(req_id: str, row: str, platform_key: str) -> tuple[Path, bool]:
    """写入台账行，返回 (台账路径, 是否新写入)；同一平台记录已登记时不重复写入。"""
    path = REPO_ROOT / "docs" / "sdlc" / req_id / "decisions.md"
    if not path.is_file():
        raise Blocked(f"未找到台账 {path.relative_to(REPO_ROOT)}，请先初始化证据包。")
    text = upgrade_if_old(path.read_text(encoding="utf-8"))
    if platform_key in text:
        return path, False
    lines = text.splitlines()
    sep_idx = next(i for i, line in enumerate(lines) if line.startswith("|---"))
    insert_at = sep_idx + 1
    while insert_at < len(lines) and lines[insert_at].startswith("|"):
        if not lines[insert_at].replace("|", "").strip():
            del lines[insert_at]
            continue
        insert_at += 1
    lines.insert(insert_at, row)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path, True


def verify(conf: dict[str, str], req_id: str, approvers: set[str], bot_operator: str):
    """核验最近一次状态变更；平台修改记录未同步时抛出 NotSynced。"""
    record_id, record = find_record(conf, req_id)
    events = history(conf, record_id)
    status_events = [(e, status_change(e)) for e in events if status_change(e)]
    if not status_events:
        raise NotSynced(f"{req_id} 没有任何状态变更记录。")
    event, (before, after) = status_events[0]
    current = single(record.get("状态"))
    if current != after:
        raise NotSynced(f"平台修改记录尚未同步（当前状态「{current}」，最近记录为「{after}」），请稍等几秒后重试。")
    if after not in DECIDED:
        raise Failed(f"{req_id} 尚未确认：最近一次状态变更为「{before}」→「{after}」。")

    operator = str(event.get("operator") or "")
    if operator == bot_operator:
        raise Failed(f"状态由应用身份「{operator}」改为「{after}」，Agent 的操作不构成人类确认。")
    if operator not in approvers:
        raise Failed(f"状态由「{operator}」改为「{after}」，此人不在确认人名单内，不构成确认。")

    submits = [e for e, sc in status_events if e["rev"] < event["rev"] and sc[1] == "待确认"]
    if not submits:
        raise NotSynced("确认之前没有「待确认」提交记录，请先用 req-submit.py 提交摘要。")
    if any(e["rev"] > event["rev"] and touches_content(e) for e in events):
        raise Failed("确认之后需求摘要或文档链接又被修改，确认已失效，请重新提交并确认。")
    # 平台修改记录可能滞后，再用当前值与提交时的值比对，确保业务方确认的就是现在这份内容。
    for name in sorted(CONTENT_FIELDS):
        submitted_value = value_at(events, name, submits[0]["rev"])
        if submitted_value != single(record.get(name)):
            raise Failed(f"「{name}」与提交确认时的内容不一致，确认已失效，请重新提交并确认。")

    return record_id, record, event, before, after, operator


def main() -> None:
    parser = argparse.ArgumentParser(description="核验需求平台确认记录并生成台账行")
    parser.add_argument("req_id")
    parser.add_argument("--version", required=True, help="目标候选版本，如 0.2.0")
    parser.add_argument("--risk", required=True, help="风险等级与已选选项，如 中")
    parser.add_argument("--gate", default="G1")
    parser.add_argument("--evidence", default="01-requirement.md")
    parser.add_argument("--role", default=DEFAULT_ROLE)
    parser.add_argument("--mode", default=DEFAULT_MODE)
    parser.add_argument("--validity", default="需求范围、风险或验收标准变更时重审")
    parser.add_argument("--supersedes", default="无")
    parser.add_argument("--decision-id")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    req_id = check_id(args.req_id)
    conf = load_conf()
    approvers = {a.strip() for a in conf.get("REQ_APPROVERS", "").split(",") if a.strip()}
    bot_operator = conf.get("REQ_BOT_OPERATOR", "").strip()
    if not approvers:
        raise Blocked("本机配置缺少 REQ_APPROVERS（人类确认人名单）。")
    if not bot_operator:
        raise Blocked("本机配置缺少 REQ_BOT_OPERATOR（Agent 写回所用应用身份的显示名）。")

    for attempt in range(1, SYNC_RETRIES + 1):
        try:
            record_id, record, event, before, after, operator = verify(conf, req_id, approvers, bot_operator)
            break
        except NotSynced as exc:
            if attempt == SYNC_RETRIES:
                raise Failed(f"{exc}（已等待平台同步 {SYNC_RETRIES} 次仍未就绪，请稍后重试）") from exc
            time.sleep(SYNC_WAIT_SECONDS)

    platform_key = f"记录 {record_id} rev {event['rev']}"
    decisions_path = REPO_ROOT / "docs" / "sdlc" / req_id / "decisions.md"
    existing = decisions_path.read_text(encoding="utf-8") if decisions_path.is_file() else ""
    decision_id = args.decision_id or next_decision_id(existing)
    row = build_row(args, req_id, record_id, record, event, before, after, decision_id)

    print(f"核验通过：{operator} 于平台记录 rev {event['rev']} 将状态改为「{after}」（结论：{DECIDED[after]}）。")
    print(row)
    if args.apply:
        path, written = apply_row(req_id, row, platform_key)
        where = path.relative_to(REPO_ROOT)
        print(f"已登记到 {where}。" if written else f"该平台记录已在 {where} 登记过，未重复写入。")
        if DECIDED[after] == "通过" and not single(record.get(G1_TIME_FIELD)):
            when = datetime.fromtimestamp(int(event["create_time"]), TZ).strftime("%Y-%m-%d %H:%M:%S")
            lark(conf, "bot", "+record-upsert", "--record-id", record_id,
                 "--json", json.dumps({G1_TIME_FIELD: when}, ensure_ascii=False))
            print(f"已用应用身份回写「{G1_TIME_FIELD}」= {when}（交付周期起点，也是巡检的已处理标记）。")


if __name__ == "__main__":
    run(main)
