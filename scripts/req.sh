#!/usr/bin/env bash
# 只读读取需求池中的一条需求。
# 用法：./scripts/req.sh <需求编号>，例如 ./scripts/req.sh TND-101
#
# 需求平台：飞书多维表格「研发需求池」。平台位置写在本机配置文件里，不入库：
#   ${REQ_SOURCE_CONF:-~/.config/tender-risk-workbench/requirement-source.env}
# 配置键：REQ_LARK_PROFILE、REQ_BASE_TOKEN、REQ_TABLE_ID（仅位置标识，不含凭据；
# 凭据由 lark-cli 保存在系统钥匙串）。说明见 docs/sdlc/project-tools.md。
#
# 退出码：0 读取成功；1 未找到、编号重复或读取失败；2 参数错误或未配置。
set -euo pipefail

CONF="${REQ_SOURCE_CONF:-$HOME/.config/tender-risk-workbench/requirement-source.env}"

if [[ $# -ne 1 ]]; then
  echo "用法：$0 <需求编号>，例如 $0 TND-101" >&2
  exit 2
fi

REQ_ID="$1"
if [[ ! "${REQ_ID}" =~ ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$ ]]; then
  echo "阻断：需求编号只能包含字母、数字、下划线和短横线，且不超过 64 位。" >&2
  exit 2
fi

if [[ ! -f "${CONF}" ]]; then
  echo "阻断：未找到需求来源配置 ${CONF}，请按 docs/sdlc/project-tools.md 由项目负责人配置。" >&2
  exit 2
fi

# 按 KEY=VALUE 逐行解析，不执行配置文件内容。
read_conf() {
  local key="$1" value
  value="$(grep -E "^${key}=" "${CONF}" | tail -n 1 | cut -d= -f2- || true)"
  if [[ -z "$value" ]]; then
    echo "阻断：配置 ${CONF} 缺少 ${key}。" >&2
    exit 2
  fi
  printf '%s' "$value"
}

PROFILE="$(read_conf REQ_LARK_PROFILE)"
BASE_TOKEN="$(read_conf REQ_BASE_TOKEN)"
TABLE_ID="$(read_conf REQ_TABLE_ID)"

for cmd in lark-cli python3; do
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "阻断：缺少必需工具 '${cmd}'。" >&2
    exit 1
  fi
done

FILTER="{\"logic\":\"and\",\"conditions\":[[\"需求编号\",\"==\",\"${REQ_ID}\"]]}"

if ! RAW="$(LARKSUITE_CLI_NO_UPDATE_NOTIFIER=1 LARKSUITE_CLI_NO_SKILLS_NOTIFIER=1 \
  lark-cli base +record-list \
    --profile "${PROFILE}" --as user \
    --base-token "${BASE_TOKEN}" --table-id "${TABLE_ID}" \
    --filter-json "${FILTER}" --limit 2 --format json 2>&1)"; then
  echo "读取失败：lark-cli 返回非零退出码。若提示登录过期，请项目负责人重新授权。" >&2
  printf '%s\n' "${RAW}" | grep -E '"(message|hint)"' >&2 || true
  exit 1
fi

REQ_ID="${REQ_ID}" python3 - "$RAW" <<'PY'
import json
import os
import sys

req_id = os.environ["REQ_ID"]
try:
    payload = json.loads(sys.argv[1])
except json.JSONDecodeError:
    print("读取失败：无法解析 lark-cli 输出。", file=sys.stderr)
    sys.exit(1)

if not payload.get("ok"):
    print("读取失败：" + str(payload.get("error", {}).get("message", "未知错误")), file=sys.stderr)
    sys.exit(1)

data = payload["data"]
rows = data.get("data") or []
if not rows:
    print(f"未找到需求 {req_id}：请确认需求池中该记录已受理并填写了需求编号。", file=sys.stderr)
    sys.exit(1)
if len(rows) > 1 or data.get("has_more"):
    print(f"阻断：需求编号 {req_id} 在需求池中不唯一，请项目负责人先处理。", file=sys.stderr)
    sys.exit(1)

record = dict(zip(data["fields"], rows[0]))
record_id = (data.get("record_id_list") or ["未知"])[0]

ORDER = [
    "需求编号", "需求标题", "状态", "优先级", "提出人及部门", "提出时间",
    "业务问题", "想要什么", "必须处理的情况", "不要做的", "怎么算做好了", "资料说明",
    "研发负责人", "证据包路径", "PR 链接", "G1 通过时间", "上线时间", "关闭时间", "最后更新",
]


def show(value):
    if value is None or value == "" or value == []:
        return "（空）"
    if isinstance(value, list):
        return "、".join(show(v) for v in value)
    if isinstance(value, dict):
        return str(value.get("name") or value.get("text") or value)
    return str(value)


print(f"# 需求 {req_id}（来源：飞书研发需求池，记录 {record_id}，只读）")
for name in ORDER + [k for k in record if k not in ORDER]:
    if name in record:
        text = show(record[name])
        if "\n" in text:
            print(f"\n## {name}\n{text}\n")
        else:
            print(f"- {name}：{text}")
PY
