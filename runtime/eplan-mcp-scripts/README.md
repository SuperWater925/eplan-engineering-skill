# EPLAN 2027 只读审计与走廊探查 C# 脚本（可选 MCP 扩展）

本目录提供两个**纯只读（`@writes false`）**的 Roslyn 热编译 C# 脚本，配合可选的实时 `eplan-mcp` 宿主（基于上游 MIT 项目 [Canary-ECAD/eplan-mcp](https://github.com/Canary-ECAD/eplan-mcp) 及性能优化分支 [chen888100-cmd/EPLAN-MCP-Skill-v2027](https://github.com/chen888100-cmd/EPLAN-MCP-Skill-v2027)）通过 `eplan_script_run` 在 **EPLAN Electric P8 2027** 会话中一次返回结构化 JSON，用于减少多轮探针编译并防止原理图中断点错配或图元压字。

> 详细五阶段协同映射与避坑规则见 [EPLAN MCP 协同桥接](../../references/07-eplan-mcp-bridge.md)。

## 脚本清单

| 文件名 | `@tool` 标识 | 读写标记 | 核心用途与输出指标 |
| :--- | :--- | :--- | :--- |
| [interruption_audit.cs](interruption_audit.cs) | `interruption_audit` | `@writes false` | 全工程扫描 `InterruptionPoint`，读取关联参考属性 `24300`/`24301`，汇总 `odd_non_star_groups`（奇数非星形中断点组）、`orphan_breakpoints`（落单未配对断点）与 `edge_margin_warnings`（右向 `BP#0 > right_safe_x` / 左向 `BP#4 < left_safe_x` 越界裁切风险），返回 `passed` 总览与分组明细。 |
| [corridor_inspect.cs](corridor_inspect.cs) | `corridor_inspect` | `@writes false` | 按 `page` / `pages` 与矩形范围 `[x_min, x_max] × [y_min, y_max]` 单次抓取目标走廊内的中断点、符号引用、显示文本与线段坐标，供公共母线布线前或文字避让前一次性摸底。 |

## 使用方式

1. 将本目录下的 `interruption_audit.cs` 与 `corridor_inspect.cs` 复制到所用 `eplan-mcp` 实例的 `dotnet/scripts/` 目录（[chen888100-cmd/EPLAN-MCP-Skill-v2027](https://github.com/chen888100-cmd/EPLAN-MCP-Skill-v2027) 已内置上述两个脚本）。
2. 在连接目标 EPLAN 会话（建议先通过 `eplan_scratch_project_create` 创建隔离副本）后调用：

```json
{
  "tool": "eplan_script_run",
  "arguments": {
    "script": "corridor_inspect",
    "args": {
      "pages": ["/1", "/2"],
      "y_max": 145
    }
  }
}
```

```json
{
  "tool": "eplan_script_run",
  "arguments": {
    "script": "interruption_audit",
    "args": {
      "right_safe_x": 395,
      "left_safe_x": 16
    }
  }
}
```

## 上游致谢与许可

- 核心三层 MCP + Roslyn 宿主架构源自 **Christian D. Lopez** 的开源项目 [Canary-ECAD/eplan-mcp](https://github.com/Canary-ECAD/eplan-mcp)（MIT License）。
- 脚本复用 `EplanMcp.Eplan` 与 `EplanMcp.Scripting` 公共契约，随本仓库统一按 MIT License 发布，详见 [LICENSE](../../LICENSE)。
