---
name: code-review
description: 实现已提供候选差异，需要独立检查时使用，为 G4 提供独立只读审查材料。
---

# 独立只读审查 · G4

- 触发条件：实现已提供候选差异，需要独立检查时使用。
- 输入：01-requirement.md、02-spec.md、04-implementation.md、05-pr.md、差异和测试证据。先核实项目 `docs/sdlc/<ID>/00-index.md`、`decisions.md` 和目标版本，缺失时列出待补信息。
- 依据：框架仓 `governance/gates.md`、`governance/risk-levels.md`、`standards/testing.md`。通过项目 `docs/sdlc/tool-versions.md` 定位对应版本。
- 权限：全程只读，不修改文件、不执行目标代码。禁止接触密钥、代写人类测试审批、擅自联网、提交或发布。

## 操作与交接

按 AC 核对实际差异、权限、兼容性、失败路径、回归与回滚。按严重性列文件位置、影响、复现、建议与残余风险。标明会话和版本，在回复中提供供执行者摘录的报告。

输出对应 `docs/sdlc/<ID>/05-pr.md` 的只读审查意见，附 ID、证据路径、风险和未验证项，交代码负责人作人类决定。看不到完整差异、缺必检证据、阻断问题未解决或审查不独立时停止，报告阻断原因与所需证据。禁止自行宣布门禁通过。
