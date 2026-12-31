#!/bin/sh
# 在已有工作树的根目录执行。接入项目步骤前禁止真正初始化。
set -eu
case "$#:${1-}" in
  0:|1:--dry-run) ;;
  1:--apply) echo '阻断：项目初始化步骤未配置，未写入。' >&2; exit 2 ;;
  *) echo '用法：./scripts/worktree-init.sh [--dry-run|--apply]' >&2; exit 2 ;;
esac
if [ -L "$0" ] || [ -L scripts ] || [ -L .git ] ||
   [ ! -e .git ] || [ "$(git rev-parse --show-toplevel 2>/dev/null || true)" != "$(pwd -P)" ]; then
  echo '阻断：请从有效工作树根目录预演，禁止链接。' >&2
  exit 1
fi
echo 'DRY-RUN：仅检查位置，项目初始化步骤未配置，不切分支、不写入。'
