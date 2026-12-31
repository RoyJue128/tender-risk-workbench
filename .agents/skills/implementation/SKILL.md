---
name: implementation
description: G3 已通过并有执行合同时使用，为 G4 提供实现及自测材料。
---

# 实现及自测 · G4

- 触发条件：G3 已通过并有执行合同时使用。
- 输入：03-tasks.md、G3 决策号、基线、授权命令与目录。先核实项目 `docs/sdlc/<ID>/00-index.md`、`decisions.md` 和目标版本，缺失时列出待补信息。
- 依据：框架仓 `governance/gates.md`、`governance/risk-levels.md`、`standards/coding.md`。通过项目 `docs/sdlc/tool-versions.md` 定位对应版本。
- 权限：仅合同指定的文件、检查和本任务证据可操作。禁止接触密钥、代写人类测试审批、擅自联网、提交或发布。

## 操作与交接

确认工作区和已有差异。建立基线测试，只在授权路径实施最小变更。执行必检并保存命令、退出码、脱敏日志、原始失败及复测，补充 05-pr.md 的 Agent 区。

输出对应 `docs/sdlc/<ID>/04-implementation.md` 的记录草案，附 ID、证据路径、风险和未验证项，交代码负责人作人类决定。出现他人改动冲突、超出合同、必检未配置或已用完两次自动修复时停止，报告阻断原因与所需证据。禁止自行宣布门禁通过。
