# 项目工具版本与受控偏差登记

本文档作为项目级补充台账，配合只读基线 [docs/sdlc/tool-versions.md](./tool-versions.md)（`enterprise-ai-sdlc` `1.0.0`，Framework HEAD `a22ae302206057fc824f9e539c0aad9eb606896e`）使用，记录本仓库锁定的工程工具版本，以及相对通用框架骨架按项目实际落地所做的受控偏差。

## 1. 锁定工具版本

| 工具 | 项目锁定版本 / 范围 | 本机实测版本 | 约束与使用位置 |
| --- | --- | --- | --- |
| `@fission-ai/openspec` | `2.5.0` | `2.5.0` | `openspec/` 规范流程；`scripts/worktree-init.sh` 校验 `>= 2.5.0` |
| `Orca` | `1.4.326` | `1.4.326` | `orca.yaml` 仅使用 Orca 1.4.326 确认支持的字段 |
| `Python` | `3.12` | `python3.12`: `3.12.14`（系统默认 `python3`: `3.14.7`） | `backend/pyproject.toml` 声明 `>=3.12`；后端 `uv sync --locked --python 3.12` 与 CI 强制锁定 Python `3.12` |
| `uv` | `0.11.14` | `0.11.14 (3fdfdc7d4 2026-05-12 aarch64-apple-darwin)` | `backend/uv.lock` 依赖安装与 `scripts/check.sh` 后端必检；CI 固定 `version: "0.11.14"` |
| `Node` | `24`（`24.x`） | `v24.22.1` | `frontend/` 类型检查、测试与构建；`scripts/worktree-init.sh` 与 CI 固定主版本 `24` |
| `npm` | `11`（`11.x`） | `11.19.1` | `frontend/package-lock.json` 锁定安装（`npm ci --ignore-scripts`）；`scripts/worktree-init.sh` 校验主版本 `11` |

## 2. 相对框架默认骨架的受控偏差

下列偏差均在 PR #1 第 2 棒范围内按本项目真实技术栈（FastAPI/Python 后端 + React/Vite/TypeScript 前端）实施，未修改 `docs/sdlc/tool-versions.md`、`.agents/skills/`、`.claude/skills/` 与业务源码。

| 文件 | 框架默认骨架行为 | 本项目实际实现（受控偏差） | 原因与风险控制 |
| --- | --- | --- | --- |
| `scripts/check.sh` | 占位脚本，直接输出未配置阻断并以退出码 `2` 退出 | 使用 `bash` + `set -euo pipefail`，基于脚本自身路径解析仓库根目录；依次执行后端 `uv run --locked ruff check`、`uv run --locked pytest` 与前端 `npm run typecheck`、`npm run test`、`npm run build`，任一失败立即返回非零退出码 | 接入真实本地与 CI 共用必检入口，杜绝假绿。密钥扫描由 CI 独立 job `secret-scan`（Gitleaks）强制执行，避免因开发者本机未安装 `gitleaks` 二进制而无法执行本地功能必检。 |
| `scripts/worktree-init.sh` | 默认 `--dry-run` 仅检查路径，`--apply` 返回退出码 `2` 阻断 | 保留默认 `--dry-run` 预演模式（不安装、不写文件）与符号链接/Git 工作树根目录防护；新增 `python3`/`uv`/`node`/`npm`/`openspec` 版本校验及锁文件存在性检查；`--apply` 仅按锁文件执行 `uv sync --locked --python 3.12` 与 `npm ci --ignore-scripts` | 保证新 worktree 可复现初始化且不执行 npm postinstall 脚本；显式检查并保留已有 `.env`，不自动写入真实凭据，不执行生产迁移或部署。 |
| `orca.yaml` | 仅启用 `setupAgentStartupPolicy: wait-for-setup`，`scripts.setup` 为注释状态（示例为 `--dry-run`） | 保留 `setupAgentStartupPolicy: wait-for-setup`，取消注释并配置 `scripts.setup: bash scripts/worktree-init.sh --apply` | 仅使用 Orca 1.4.326 确认支持的字段，使新建 worktree 时自动完成受控的锁文件依赖恢复；首次在仓库启用前仍需人类审查并在 Orca 中批准项目钩子信任设置。 |
| `.worktreeinclude` | 全部注释，默认不复制任何文件 | 仅放行 `.env.example` | 仅将公开示例文件同步到新 worktree，严禁放行真实 `.env` 或任何含凭据文件。 |
| `.github/workflows/ci.yml` | 框架初始化阶段未自带项目 CI | 新增针对 `main` 的 `pull_request` / `push` 工作流，包含固定命名的 `quality-gate`（锁文件安装后调用 `./scripts/check.sh`）与 `secret-scan`（`gitleaks/gitleaks-action@v2`，`fetch-depth: 0`，无 `continue-on-error`） | 提供远端不可绕过的质量门禁与密钥扫描阻断；需在 GitHub 分支保护规则中将 `quality-gate` 与 `secret-scan` 设为必过状态检查。 |
| `.github/pull_request_template.md` | 框架初始化阶段未自带 GitHub PR 模板 | 新增企业规范 PR 模板，显式隔离「Agent 改动与实测证据区」和「人类测试与审批区（禁止 AI 代写）」，纳入需求 ID、Spec SHA、风险、回滚与证据路径 | 与 `AGENTS.md` 及 `docs/sdlc/` 门禁契约保持一致，防止 AI 代填人工测试与审批区。 |
