#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"

for cmd in uv npm; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "阻断：缺少必检工具 '$cmd'，请先安装并确认 PATH 配置。" >&2
    exit 1
  fi
done

echo "[check] 仓库根目录: $REPO_ROOT"

echo "[check] 1/2 后端必检: uv run --locked ruff check && uv run --locked pytest"
(
  cd "$REPO_ROOT/backend" &&
    uv run --locked ruff check &&
    uv run --locked pytest
)

echo "[check] 2/2 前端必检: npm run typecheck && npm run test && npm run build"
(
  cd "$REPO_ROOT/frontend" &&
    npm run typecheck &&
    npm run test &&
    npm run build
)

echo "[check] 全部本地必检通过。"
