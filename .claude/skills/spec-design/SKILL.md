---
name: spec-design
description: G1 已通过，需要设计可执行方案时使用，为 G2 提供规格设计材料。
---

# 规格设计 · G2

- 触发条件：G1 已通过，需要设计可执行方案时使用。
- 输入：01-requirement.md、G1 决策号、现有接口与限制。先核实项目 `docs/sdlc/<ID>/00-index.md`、`decisions.md` 和目标版本，缺失时列出待补信息。
- 依据：框架仓 `governance/gates.md`、`governance/risk-levels.md`、`standards/spec.md`。通过项目 `docs/sdlc/tool-versions.md` 定位对应版本。
- 权限：默认只读，获授权后仅起草本阶段非人工区记录。禁止接触密钥、代写人类测试审批、擅自联网、提交或发布。

## 操作与交接

逐项比较选项和影响，定义输入输出、异常、权限、兼容、可测阈值与回滚。按 AC 建立用例映射，标记需要专项人审的风险。

输出对应 `docs/sdlc/<ID>/02-spec.md` 的记录草案，附 ID、证据路径、风险和未验证项，交技术负责人作人类决定。AC 无法测试、缺少恢复方案或高风险专项审查缺席时停止，报告阻断原因与所需证据。禁止自行宣布门禁通过。
