# 项目工具版本与受控偏差登记

本文档作为项目级补充台账，配合只读基线 [docs/sdlc/tool-versions.md](./tool-versions.md)（`enterprise-ai-sdlc` `1.0.1`，Framework HEAD `8424623c58b4006145af903c278c51db99317482`；2027-01-02 由 `1.0.0` 升级，1.0.1 仅改台账规则、门禁说明与执行约束，项目骨架文件未变）使用，记录本仓库锁定的工程工具版本，以及相对通用框架骨架按项目实际落地所做的受控偏差。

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
| `AGENTS.md` | 框架通用协作约定，未指定需求来源与平台确认 | 新增「需求来源」与「G1 需求确认流程」两条约定，并把首条中的人类授权改为「在平台上决定、台账登记平台记录」（对齐框架 1.0.1） | 让各阶段 Agent 无需在提示词中交代需求位置；其余原文未改。框架 `verify-project.sh` 会持续报告该文件差异，属已登记的受控偏差。 |

框架 `scripts/verify-project.sh` 会报告 `AGENTS.md`、`orca.yaml`、`.worktreeinclude`、`scripts/worktree-init.sh`、`scripts/check.sh` 共 5 处差异，均为上表已登记的受控偏差，不代表校验通过，也不应为消除提示而改回框架默认。

## 3. 需求来源

| 项目 | 约定 |
| --- | --- |
| 需求平台 | 飞书多维表格「研发需求池」。业务方通过「需求提交」表单提出；项目负责人评审受理时填写需求编号（如 `TND-101`）、优先级，并将状态改为「已受理」。 |
| 读取方式 | `./scripts/req.sh <需求编号>`：经 `lark-cli` 以项目负责人授权的用户身份只读查询，按编号精确匹配；未找到、编号重复、未配置或读取失败均以非零退出码阻断。 |
| 本机配置 | `~/.config/tender-risk-workbench/requirement-source.env`（可用环境变量 `REQ_SOURCE_CONF` 覆盖），键为 `REQ_LARK_PROFILE`、`REQ_BASE_TOKEN`、`REQ_TABLE_ID`，以及 G1 核验用的 `REQ_APPROVERS`（人类确认人飞书显示名，逗号分隔）、`REQ_BOT_OPERATOR`（Agent 写回所用应用身份在修改记录中的显示名）。仅含位置标识、不含凭据，因本仓库公开而不入库；凭据由 `lark-cli` 保存在系统钥匙串。脚本逐行解析该文件，不执行其内容。 |
| 写回边界 | Agent 不得修改业务方填写的需求内容。`./scripts/req-submit.py` 以应用身份（飞书应用 `Roy CLI`，已授予该表格编辑权限）只写「需求摘要」「需求文档链接」，并把状态从「已受理」「退回修改」「待确认」改为「待确认」；`./scripts/req-status.py` 以同一应用身份推进进度状态（需求已确认→规格中→开发中→验收中）；`./scripts/req-confirm.py --apply` 在结论为通过时，以同一应用身份回写「G1 通过时间」（取业务方确认的平台时间）。其余字段与状态一律不写。 |
| G1 确认 | 业务方在飞书需求池阅读摘要后，亲自把状态改为「需求已确认」或「退回修改」（退回时填「确认意见」）。`./scripts/req-confirm.py` 读取平台修改记录核验：最近一次状态变更须为上述二者之一；操作人须在 `REQ_APPROVERS` 名单内且不是 `REQ_BOT_OPERATOR`；确认前须有「待确认」提交；确认后摘要或链接被改则确认失效；当前值须与提交时一致。核验通过后按框架 1.0.1 生成台账行，`--apply` 写入 `docs/sdlc/<需求编号>/decisions.md`，同一平台记录不重复登记；1.0.0 格式的空台账会自动升级为 1.0.1 格式。平台修改记录有数秒到数十秒的同步延迟，脚本检测到未同步时会提示稍后重试。 |
| 自动登记 | Orca 自动化「G1 确认后自动登记」挂在「标书-产品经理」下，每 2 分钟运行前置检查 `./scripts/req-pending.py`：只读查询「状态=需求已确认 且 G1 通过时间为空」的需求，有则退出码 0 并唤醒 Bot，无则跳过本轮（前置检查不调用 AI，不产生模型费用）。Bot 被唤醒后在对应需求的 G1 工作区运行 `req-confirm.py --apply` 并把台账提交进 G1 PR；回写「G1 通过时间」后该需求不再被巡检到。飞书改状态无法直接触发 Orca（Orca 事件源目前仅 GitHub、Slack），因此采用定时前置检查。 |
| 自动接棒 | 飞书巡检与 GitHub 研发接棒完全解耦：① **飞书巡检（业务平台→研发）**：只负责把业务方在飞书做出的决定带入仓库（见上一行「自动登记」）；`./scripts/req-status.py` 仅用于单向同步工程进度（规格中→开发中→验收中）给业务方查看，不驱动研发接棒。② **GitHub 事件接棒（研发内部流转）**：4 个下游 Bot 连接 GitHub，订阅 `github.pr_merged`、`github.pr_opened`、`github.ci_failed` 事件；唤醒后先运行纯 GitHub 确定性路由脚本 `./scripts/route.py --pr <编号> --event <事件> --bot "<本岗Bot名>"`（只看 PR 分支、变更文件与 `origin/main` 状态，不查飞书），`matched=false` 立即跳过，`matched=true` 才按指令开工：G1 合并→系统架构师（G2/G3）、G2/G3 合并→研发工程师（T01 契约）、T01 合并→并行唤醒研发工程师（T02 后端 + T03 前端）与测试与审查官（T04 评测）、代码/契约/集成 PR 打开→测试与审查官（G4 独立评审，评测 PR 跳过防自审）、T02/T03/T04 均合入→研发工程师（T05 集成）、T05 合并→发布运维官（G5 验收发布准备）、G5 合并→发布运维官（G6 复盘）、CI 失败→对应实现方限 2 次修复。已知限制：本机各 Bot 共用同一 GitHub 账号，「Agent 不合并 PR」目前靠规则约束；企业部署时应为 Agent 单独建无合并权限的账号。 |
| 替换平台 | 换成禅道、云效、Jira 等平台时，只需替换 `scripts/req.sh` 与 `scripts/reqsource.py` 的平台访问实现并保持输出格式，`AGENTS.md` 与各阶段规则不变。 |
