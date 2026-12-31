#!/usr/bin/env bash
set -euo pipefail

MODE="dry-run"
case "$#:${1-}" in
  0:|1:--dry-run)
    MODE="dry-run"
    ;;
  1:--apply)
    MODE="apply"
    ;;
  *)
    echo "用法：./scripts/worktree-init.sh [--dry-run|--apply]" >&2
    exit 2
    ;;
esac

if [ -L "${BASH_SOURCE[0]}" ] || [ -L scripts ] || [ -L .git ] ||
   [ ! -e .git ] || [ "$(git rev-parse --show-toplevel 2>/dev/null || true)" != "$(pwd -P)" ]; then
  echo "阻断：请从有效 Git 工作树根目录执行，禁止符号链接。" >&2
  exit 1
fi

REPO_ROOT="$(pwd -P)"
FAILED=0

extract_semver() {
  local raw="$1"
  if [[ "$raw" =~ ([0-9]+)\.([0-9]+)(\.([0-9]+))? ]]; then
    printf '%s.%s.%s\n' "${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}" "${BASH_REMATCH[4]:-0}"
    return 0
  fi
  return 1
}

version_ge() {
  local actual="$1"
  local required="$2"
  local a1 a2 a3 r1 r2 r3
  IFS=. read -r a1 a2 a3 <<< "$actual"
  IFS=. read -r r1 r2 r3 <<< "$required"
  a1="${a1:-0}"; a2="${a2:-0}"; a3="${a3:-0}"
  r1="${r1:-0}"; r2="${r2:-0}"; r3="${r3:-0}"
  if (( a1 != r1 )); then
    (( a1 > r1 ))
    return
  fi
  if (( a2 != r2 )); then
    (( a2 > r2 ))
    return
  fi
  (( a3 >= r3 ))
}

check_tool() {
  local name="$1"
  local rule="$2"
  local min_ver="$3"
  local raw ver major

  if ! command -v "$name" >/dev/null 2>&1; then
    echo "  [FAIL] ${name}: 未安装（要求: ${rule}）" >&2
    FAILED=1
    return
  fi

  raw="$("$name" --version 2>&1 | head -n 1 || true)"
  if ! ver="$(extract_semver "$raw")"; then
    echo "  [FAIL] ${name}: 无法解析版本号，原始输出: ${raw}（要求: ${rule}）" >&2
    FAILED=1
    return
  fi

  major="${ver%%.*}"
  case "$name" in
    python3)
      if (( major == 3 )) && version_ge "$ver" "$min_ver"; then
        echo "  [OK]   ${name}: ${ver}（要求: ${rule}；后端锁文件安装固定使用 --python 3.12）"
      else
        echo "  [FAIL] ${name}: ${ver}（要求: ${rule}）" >&2
        FAILED=1
      fi
      ;;
    node|npm)
      if (( major == ${min_ver%%.*} )) && version_ge "$ver" "$min_ver"; then
        echo "  [OK]   ${name}: ${ver}（要求: ${rule}）"
      else
        echo "  [FAIL] ${name}: ${ver}（要求: ${rule}）" >&2
        FAILED=1
      fi
      ;;
    uv|openspec)
      if version_ge "$ver" "$min_ver"; then
        echo "  [OK]   ${name}: ${ver}（要求: ${rule}）"
      else
        echo "  [FAIL] ${name}: ${ver}（要求: ${rule}）" >&2
        FAILED=1
      fi
      ;;
  esac
}

echo "[worktree-init] 模式: $MODE"
echo "[worktree-init] 工作树根目录: $REPO_ROOT"
echo "[worktree-init] 检查工具链版本:"
check_tool python3 ">=3.12" "3.12.0"
check_tool uv ">=0.11.14（项目锁定 0.11.14）" "0.11.14"
check_tool node "24.x" "24.0.0"
check_tool npm "11.x" "11.0.0"
check_tool openspec ">=2.5.0（项目锁定 2.5.0）" "2.5.0"

if command -v uv >/dev/null 2>&1; then
  if py312_path="$(uv python find 3.12 2>/dev/null || true)" && [ -n "$py312_path" ]; then
    echo "  [OK]   uv python 3.12: $py312_path"
  else
    echo "  [WARN] uv python 3.12: 本机未发现预装 Python 3.12，--apply 时 uv 将按配置查找或拉取 3.12"
  fi
fi

echo "[worktree-init] 检查锁文件:"
for lockfile in backend/uv.lock frontend/package-lock.json; do
  if [ -f "$REPO_ROOT/$lockfile" ]; then
    echo "  [OK]   $lockfile"
  else
    echo "  [FAIL] 缺少锁文件: $lockfile" >&2
    FAILED=1
  fi
done

echo "[worktree-init] 检查 .env 安全策略:"
if [ -e "$REPO_ROOT/.env" ]; then
  echo "  [KEEP] 检测到已有 .env，按安全规范原样保留，绝不覆写。"
else
  echo "  [INFO] 当前无 .env；按安全规范不自动复制或生成真实凭据（公开示例见 .env.example）。"
fi

echo "[worktree-init] 计划执行的锁文件安装步骤:"
echo "  1. (cd backend && uv sync --locked --python 3.12)"
echo "  2. (cd frontend && npm ci --ignore-scripts)"

if [ "$MODE" = "dry-run" ]; then
  if [ "$FAILED" -ne 0 ]; then
    echo "DRY-RUN 失败：存在缺失或不满足版本要求的工具/锁文件，未执行安装、未写入任何文件。" >&2
    exit 1
  fi
  echo "DRY-RUN：预演检查通过；未执行依赖安装，未修改任何文件，未执行数据库迁移或部署。"
  exit 0
fi

if [ "$FAILED" -ne 0 ]; then
  echo "阻断：工具版本或锁文件校验未通过，已中止初始化，未执行安装。" >&2
  exit 1
fi

echo "[worktree-init] 1/2 安装后端锁定依赖..."
(
  cd "$REPO_ROOT/backend" &&
    uv sync --locked --python 3.12
)

echo "[worktree-init] 2/2 安装前端锁定依赖..."
(
  cd "$REPO_ROOT/frontend" &&
    npm ci --ignore-scripts
)

echo "[worktree-init] 初始化完成（未覆写 .env，未执行生产迁移或部署）。"
