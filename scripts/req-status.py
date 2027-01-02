#!/usr/bin/env python3
"""推进需求在飞书需求池里的进度状态（Agent 认领下一阶段时使用）。

用法：
    ./scripts/req-status.py <需求编号> <新状态>

以应用（机器人）身份写回，只允许下面这些「进度」推进：
    需求已确认 → 规格中      系统架构师开始 G2/G3 时认领
    规格中     → 开发中      研发工程师开始实现时认领
    开发中     → 验收中      实现与 G4 评审完成、提交业务验收时
「需求已确认」「退回修改」「已上线」「已关闭」等属于人的决定，脚本一律拒绝。
本脚本仅做「工程进度单向同步给业务方看」，不作为 GitHub 研发内部接棒的触发条件（研发接棒由
GitHub PR 事件 + scripts/route.py 驱动）；同步失败不阻断研发流程。
退出码：0 成功；1 当前状态不允许该推进或平台失败；2 参数错误或未配置。
"""

from __future__ import annotations

import argparse
import json

from reqsource import Blocked, Failed, check_id, find_record, lark, load_conf, run, single

TRANSITIONS = {
    "规格中": "需求已确认",
    "开发中": "规格中",
    "验收中": "开发中",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="推进需求进度状态（应用身份）")
    parser.add_argument("req_id")
    parser.add_argument("to_status")
    args = parser.parse_args()

    req_id = check_id(args.req_id)
    target = args.to_status.strip()
    if target not in TRANSITIONS:
        raise Blocked(f"只允许推进到 {'、'.join(TRANSITIONS)}；「{target}」属于人的决定或不在流程内。")

    conf = load_conf()
    record_id, record = find_record(conf, req_id)
    current = single(record.get("状态"))
    if current == target:
        print(f"{req_id} 已是「{target}」，无需推进。")
        return
    if current != TRANSITIONS[target]:
        raise Failed(f"{req_id} 当前为「{current}」，只有「{TRANSITIONS[target]}」时才能推进到「{target}」。")

    lark(conf, "bot", "+record-upsert", "--record-id", record_id,
         "--json", json.dumps({"状态": target}, ensure_ascii=False))
    print(f"{req_id} 状态「{current}」→「{target}」（应用身份写回，记录 {record_id}）。")


if __name__ == "__main__":
    run(main)
