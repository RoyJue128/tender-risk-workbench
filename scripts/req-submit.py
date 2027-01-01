#!/usr/bin/env python3
"""把需求文档提交给业务方确认：写回需求摘要和文档链接，并把状态改为「待确认」。

用法：
    ./scripts/req-submit.py <需求编号> --summary-file <摘要文件> --doc-url <文档或 PR 链接>

以应用（机器人）身份写回，修改记录中会显示为应用，便于与人类确认区分。
只写「需求摘要」「需求文档链接」「状态」三个字段，不修改业务方填写的需求内容。
仅当当前状态为「已受理」「退回修改」「待确认」时允许提交。
退出码：0 成功；1 状态不允许或平台失败；2 参数错误或未配置。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from reqsource import Blocked, Failed, check_id, find_record, lark, load_conf, run, single

ALLOWED_FROM = ("已受理", "退回修改", "待确认")
MAX_SUMMARY = 3000


def main() -> None:
    parser = argparse.ArgumentParser(description="提交需求摘要给业务方确认")
    parser.add_argument("req_id")
    parser.add_argument("--summary-file", required=True)
    parser.add_argument("--doc-url", required=True)
    args = parser.parse_args()

    req_id = check_id(args.req_id)
    summary_path = Path(args.summary_file)
    if not summary_path.is_file():
        raise Blocked(f"摘要文件不存在：{summary_path}")
    summary = summary_path.read_text(encoding="utf-8").strip()
    if not summary:
        raise Blocked("摘要为空。")
    if len(summary) > MAX_SUMMARY:
        raise Blocked(f"摘要超过 {MAX_SUMMARY} 字，请精简为一页。")
    if not args.doc_url.startswith("https://"):
        raise Blocked("文档链接须为 https 链接。")

    conf = load_conf()
    record_id, record = find_record(conf, req_id)
    status = single(record.get("状态"))
    if status not in ALLOWED_FROM:
        raise Failed(f"当前状态为「{status}」，只有 {'、'.join(ALLOWED_FROM)} 时才能提交确认。")

    fields = {"需求摘要": summary, "需求文档链接": args.doc_url, "状态": "待确认"}
    lark(conf, "bot", "+record-upsert", "--record-id", record_id,
         "--json", json.dumps(fields, ensure_ascii=False))
    print(f"已提交 {req_id} 给业务方确认：状态「{status}」→「待确认」（记录 {record_id}，应用身份写回）。")
    print("请业务方在飞书需求池阅读摘要，并把状态改为「需求已确认」或「退回修改」（退回时填写确认意见）。")


if __name__ == "__main__":
    run(main)
