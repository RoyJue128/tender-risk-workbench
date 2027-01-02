#!/usr/bin/env python3
"""巡检需求池：列出业务方已确认、尚未登记的需求，供 Orca 自动化的前置检查使用。

用法：
    ./scripts/req-pending.py

判定：状态为「需求已确认」且「G1 通过时间」为空。req-confirm.py --apply 登记完成后会回写
「G1 通过时间」，之后该需求不再出现在巡检结果里。
只读，不调用 AI，不修改任何数据。
退出码：0 有待登记的需求（逐行打印需求编号）；1 没有待登记的需求或读取失败；2 未配置。
前置检查只在退出码为 0 时唤醒 Bot，所以「没有」和「失败」都会跳过本轮。
"""

from __future__ import annotations

import json
import sys

from reqsource import Failed, lark, load_conf, run, single

CONFIRMED = "需求已确认"
G1_TIME_FIELD = "G1 通过时间"


def main() -> None:
    conf = load_conf()
    flt = json.dumps({"logic": "and", "conditions": [["状态", "intersects", [CONFIRMED]]]}, ensure_ascii=False)
    data = lark(conf, "user", "+record-list", "--filter-json", flt,
                "--field-id", "需求编号", "--field-id", "状态", "--field-id", G1_TIME_FIELD,
                "--limit", "200", "--format", "json")
    if data.get("has_more"):
        raise Failed("已确认的需求超过 200 条，超出巡检范围，请项目负责人处理。")
    fields = data.get("fields") or []
    pending = []
    for row in data.get("data") or []:
        record = dict(zip(fields, row))
        req_id = single(record.get("需求编号"))
        if req_id and single(record.get("状态")) == CONFIRMED and not single(record.get(G1_TIME_FIELD)):
            pending.append(req_id)
    if not pending:
        print("没有待登记的需求。")
        sys.exit(1)
    for req_id in pending:
        print(req_id)


if __name__ == "__main__":
    run(main)
