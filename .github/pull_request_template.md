<!--
企业规范 PR 模板（对齐 AGENTS.md 与 docs/sdlc/ 门禁要求）。
重要约定：
1. 本模板严格区分「Agent 改动与实测证据区」和「人类测试与审批区」。
2. 严禁任何 AI/Agent 代填、补写或勾选人类测试与审批区。
-->

## 一、基本信息与追溯（Agent 改动与实测证据区）

- **需求 ID**：`docs/sdlc/<ID>/00-index.md`（若为仓库基础初始化 PR，注明对应初始化工单/任务号）
- **Spec SHA**：`<填写对应 02-spec.md / OpenSpec 变更提交 SHA，若无则写 N/A 并说明原因>`
- **关联门禁决策**：`docs/sdlc/<ID>/decisions.md`（引用 G1/G2/G3 人类授权编号）
- **目标分支 / 来源分支**：`main` <- `<feature-or-chore-branch>`

## 二、改动摘要与受控范围（Agent 改动与实测证据区）

- **改动目标**：
- **主要改动文件**：
  - `<path/to/file>`：`<改动说明>`
- **范围核对**：
  - [ ] 仅修改批准/执行合同范围内的文件
  - [ ] 未触碰禁改目录、生产密钥、生产迁移或未经授权的配置

## 三、风险评估与回滚方案（Agent 改动与实测证据区）

- **风险等级**：`Low / Medium / High`（依据框架仓 `governance/risk-levels.md`）
- **已知风险与残余风险**：
  - 
- **未验证项**：
  - 
- **回滚方案**：
  - 回滚方式（如 `git revert <merge-commit-sha>` 或恢复对应配置文件）及回滚后验证命令：
  - 

## 四、实测与证据路径（Agent 改动与实测证据区）

- **SDLC 证据路径**：
  - 需求：`docs/sdlc/<ID>/01-requirement.md`
  - 规格：`docs/sdlc/<ID>/02-spec.md`
  - 任务合同：`docs/sdlc/<ID>/03-tasks.md`
  - 实现与自测：`docs/sdlc/<ID>/04-implementation.md`
  - 独立审查材料：`docs/sdlc/<ID>/05-pr.md`
- **本地必检实测记录**（须贴出真实命令、退出码与关键输出，禁止伪造或省略失败记录）：
  - `bash -n scripts/*.sh`：退出码 `___`
  - `./scripts/worktree-init.sh --dry-run`：退出码 `___`
  - `./scripts/check.sh`：退出码 `___`
- **CI 门禁状态**：
  - `quality-gate`：`<Pending / Pass / Fail + Run URL>`
  - `secret-scan`：`<Pending / Pass / Fail + Run URL>`

---

## 五、人类测试与审批区（禁止 AI 代写）

> **强制红线**：以下区域必须由人类代码负责人、独立审查者及测试/UAT 负责人亲自实测、核验并填写。**严禁任何 AI/Agent 代填、补写、预勾选或宣布门禁通过。**

### 5.1 独立代码审查签核（人类填写）

- **审查人**：
- **审查结论**：`[ ] 通过` / `[ ] 退回修改`
- **审查意见与残余风险确认**：
- **日期**：

### 5.2 人类实测 / UAT 验证（人类填写）

- **测试 / UAT 负责人**：
- **验证环境与版本**：
- **UAT 证据路径**：`docs/sdlc/<ID>/06-uat.md`（或实测截图/日志链接）
- **实测结论**：`[ ] 通过` / `[ ] 不通过` / `[ ] 本次基础架构变更不涉及业务 UAT（需说明原因）`
- **签字与日期**：

### 5.3 门禁与合并审批（人类填写）

- **审批人（代码/发布负责人）**：
- **决策记录引用**：`docs/sdlc/<ID>/decisions.md`（决策号：）
- **审批结论**：`[ ] 批准合并` / `[ ] 拒绝合并`
- **日期**：
