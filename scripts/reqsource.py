"""需求平台（飞书「研发需求池」）公共访问层，供 req-submit.py 与 req-confirm.py 使用。

只用 Python 标准库。平台位置与确认人名单来自本机配置文件（不入库）：
    ${REQ_SOURCE_CONF:-~/.config/tender-risk-workbench/requirement-source.env}
说明见 docs/sdlc/project-tools.md 第 3 节。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
DEFAULT_CONF = Path.home() / ".config" / "tender-risk-workbench" / "requirement-source.env"
REQUIRED_KEYS = ("REQ_LARK_PROFILE", "REQ_BASE_TOKEN", "REQ_TABLE_ID")


class Blocked(Exception):
    """阻断：参数错误或未配置，退出码 2。"""


class Failed(Exception):
    """失败：未找到、不满足条件或平台读取失败，退出码 1。"""


def load_conf() -> dict[str, str]:
    path = Path(os.environ.get("REQ_SOURCE_CONF", str(DEFAULT_CONF))).expanduser()
    if not path.is_file():
        raise Blocked(f"未找到需求来源配置 {path}，请按 docs/sdlc/project-tools.md 由项目负责人配置。")
    conf: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        conf[key.strip()] = value.strip()
    missing = [k for k in REQUIRED_KEYS if not conf.get(k)]
    if missing:
        raise Blocked(f"配置 {path} 缺少 {'、'.join(missing)}。")
    return conf


def check_id(req_id: str) -> str:
    if not ID_PATTERN.match(req_id):
        raise Blocked("需求编号只能包含字母、数字、下划线和短横线，且不超过 64 位。")
    return req_id


def lark(conf: dict[str, str], identity: str, *args: str) -> dict:
    """调用 lark-cli base 子命令并返回成功信封中的 data。identity 为 user 或 bot。"""
    cmd = [
        "lark-cli", "base", *args,
        "--profile", conf["REQ_LARK_PROFILE"], "--as", identity,
        "--base-token", conf["REQ_BASE_TOKEN"], "--table-id", conf["REQ_TABLE_ID"],
    ]
    env = dict(os.environ, LARKSUITE_CLI_NO_UPDATE_NOTIFIER="1", LARKSUITE_CLI_NO_SKILLS_NOTIFIER="1")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60, check=False)
    except FileNotFoundError as exc:
        raise Failed("缺少必需工具 lark-cli。") from exc
    except subprocess.TimeoutExpired as exc:
        raise Failed("调用飞书超时。") from exc
    raw = proc.stdout if proc.returncode == 0 else (proc.stderr or proc.stdout)
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise Failed("无法解析 lark-cli 输出。") from exc
    if proc.returncode != 0 or not payload.get("ok"):
        err = payload.get("error", {})
        hint = err.get("hint") or ""
        raise Failed(f"飞书调用失败（{identity} 身份）：{err.get('message', '未知错误')}。{hint}".strip())
    return payload.get("data", {})


def find_record(conf: dict[str, str], req_id: str) -> tuple[str, dict]:
    """按需求编号精确查找唯一记录，返回 (record_id, 字段名→值)。"""
    flt = json.dumps({"logic": "and", "conditions": [["需求编号", "==", req_id]]}, ensure_ascii=False)
    data = lark(conf, "user", "+record-list", "--filter-json", flt, "--limit", "2", "--format", "json")
    rows = data.get("data") or []
    if not rows:
        raise Failed(f"未找到需求 {req_id}：请确认需求池中该记录已受理并填写了需求编号。")
    if len(rows) > 1 or data.get("has_more"):
        raise Failed(f"需求编号 {req_id} 在需求池中不唯一，请项目负责人先处理。")
    return data["record_id_list"][0], dict(zip(data["fields"], rows[0]))


def single(value) -> str:
    """把单选或文本单元格值转成字符串。"""
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return "" if value is None else str(value)


def history(conf: dict[str, str], record_id: str, max_pages: int = 20) -> list[dict]:
    """读取单条记录的全部修改记录，按 rev 降序返回。"""
    items: list[dict] = []
    max_version: str | None = None
    for _ in range(max_pages):
        args = ["+record-history-list", "--record-id", record_id, "--page-size", "50"]
        if max_version:
            args += ["--max-version", max_version]
        data = lark(conf, "user", *args)
        items.extend(data.get("items") or [])
        if not data.get("has_more"):
            break
        max_version = str(data.get("next_max_version"))
    else:
        raise Failed("修改记录过多，超出读取上限，请项目负责人处理。")
    return sorted(items, key=lambda x: x.get("rev", 0), reverse=True)


def run(main) -> None:
    try:
        main()
    except Blocked as exc:
        print(f"阻断：{exc}", file=sys.stderr)
        sys.exit(2)
    except Failed as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
