# 可选本机 EPLAN MCP 实时协同桥接手册

本文件说明如何在保留仓库内置原生 CLI（`runtime/eplan-api-kit` / `EplanApiLauncher.exe`）为主线的基础上，按需接入实时 `eplan-mcp` 服务端（基于开源项目 [Canary-ECAD/eplan-mcp](https://github.com/Canary-ECAD/eplan-mcp) 及 EPLAN 2027 优化加固分支 [chen888100-cmd/EPLAN-MCP-Skill-v2027](https://github.com/chen888100-cmd/EPLAN-MCP-Skill-v2027)），将 `eplan-engineering` 的**制图标准、R01 Excel 门禁、Data Portal 精确查号与验收规则**与交互式 EPLAN 隔离副本控制、Roslyn 在线脚本执行打通。

> 本手册所述 MCP 桥接为**可选增强能力**：未部署 `eplan-mcp` 时，仍可直接按照 [原生工程与验收](04-native-workflow-and-qa.md) 与 [配置、初始化及同步](06-config-and-sync.md) 使用 `setup.ps1` 与 `EplanApiLauncher.exe` 完成全流程。

---

## 一、 职责定位与分工边界

| 能力层 | 负责主体 | 核心职责 |
| :--- | :--- | :--- |
| **工程规范与静态门禁** | `eplan-engineering` 技能与 `scripts/` | 制图与配线默认/覆盖标准、15 表 R01 Excel 校验、Data Portal 精确查号与真 2D 核验、库安全合并约束、发布包清单与隐私审查 |
| **内置批量原生 CLI** | `runtime/eplan-api-kit`（`EplanApiLauncher.exe`） | 标准化批处理出图、原生回读、`verify-panel-form`、`render-dxf`、`create-2d-macro`、`build-reports` 与恢复校验 |
| **可选实时交互 MCP** | `eplan-mcp`（如 [chen888100-cmd/EPLAN-MCP-Skill-v2027](https://github.com/chen888100-cmd/EPLAN-MCP-Skill-v2027)） | 连接运行中的 EPLAN Electric P8 会话、创建与清理隔离副本（`scratch`）、只读页面与连线探查、交互式放置与在线执行 Roslyn C# 脚本 |

---

## 二、 EPLAN 2027.0.3 加固分支实测性能与安全基线

以下指标均来自针对 **EPLAN Electric P8 2027.0.3**（`.NET 8 / coreclr`）加固后的 [chen888100-cmd/EPLAN-MCP-Skill-v2027](https://github.com/chen888100-cmd/EPLAN-MCP-Skill-v2027) 同机对比测试，供评估在线脚本吞吐与资源隔离表现时参考：

| 验证维度 | 原始基线 | 优化后实测 | 改善幅度 |
| :--- | :--- | :--- | :--- |
| **动态 C# 脚本（50 次唯一编译 + 运行 + 卸载）** | `1836.71 ms` | `176.74 ms`（30x 压测均值 `104.42 ms`） | **10.4x – 17.6x** |
| **内联脚本首次执行 / 热缓存重复执行** | `1949.77 ms` / `447.92 ms` | `179.32 ms` / `103.56 – 109.55 ms` | **10.9x** / **4.1x – 4.3x** |
| **`eplan_live_query_pages`（热态 5x）** | `135.19 ms` | `13.28 ms` | **~10.2x** |
| **`eplan_live_query_functions`（热态 5x）** | — | `20.41 ms` | **~7.6x** |
| **`eplan_live_read_page`（紧凑 JSON 默认输出）** | `156.86 ms` | `17.41 ms`（响应体积 `-52.6%`） | **~9.0x** |
| **`eplan_live_objects_read` / `eplan_live_read_connections`** | `169.07 ms` / `194.60 ms` | `20.05 ms` / `37.59 ms` | **~8.4x** / **~5.2x** |
| **`.NET 8` ALC 卸载与 EPLAN 句柄增量** | `0/50` 同步卸载，句柄 `+78` | `60/60 (100%)` 卸载，`collectible=0`，句柄增量 `0 ~ +2` | **消除程序集与句柄泄漏** |
| **32 路并发 `streamable-http`（含令牌鉴权）** | 无鉴权/串行竞争风险 | 未鉴权返回 `401`，32/32 全部成功（`878.6 ms`），`0` 次 `EplanBusy` | **并发排队零冲突** |

关键安全机制包括：**Roslyn AST 沙箱**（默认拦截网络访问、原生互操作、注册表与非授权磁盘 IO、`unsafe`/`DllImport`）、**事务自动回滚**（异常时先执行 `UndoStep.DoUndo(false)` 再释放锁）与 **`MCP_AUTH_TOKEN` HTTP 令牌鉴权**（仅限本地可信回环或带令牌访问）。

---

## 三、 五阶段协同工作流（Skill + 可选 MCP）

### 阶段 0：环境体检与会话建立

1. 先按 [配置、初始化及同步](06-config-and-sync.md) 运行 `setup.ps1` 与 `scripts/preflight_env.py`，确认本机 EPLAN 安装路径、主数据目录、部件库及 Python 依赖（`openpyxl`、`pymupdf`）。
2. 若需在线协同：调用 `eplan_status`、`eplan_versions`；未连接时调用 `eplan_connect(version="2027")`（EPLAN 2027 下 `eplan_servers` 返回空数组属于常见现象，`eplan_connect` 会自动探测本地 Remote Client 监听端口），并调用 `eplan_script_hello` 核实 `.NET 8` 宿主与 API 许可状态；如遇超时优先用 `eplan_list_dialogs` 检查模态弹窗。
3. 对不确定的 Action 或 DataModel 成员，先通过 `eplan_action_catalog` / `eplan_action_describe` 与 `eplan_api_types` / `eplan_api_describe` 核实，切勿凭记忆猜参数。

### 阶段 1：R01 工程资料门禁与样页只读探查

1. **资料静检**：继续使用 `scripts/generate_intake_template.py` 与 `scripts/inspect_intake.py --check-refs --strict`，确保跨表引用与正式记录闭环。
2. **样页只读探查**（不改原工程）：通过 `eplan_live_query_pages`、`eplan_live_query_functions`、`eplan_live_read_page` 与 `eplan_live_symbol_catalog` / `eplan_list_layers` 提取实际页段、结构代号、符号库变体与图层约定；必要时配合内置只读脚本 `project_info` / `page_inspect` / `symbol_library_inspect` / `layer_table`。

### 阶段 2：Data Portal 查号与部件库安全同步

1. **批量 R01 查号**：使用 `scripts/partscheck_match.py --check-2d` 完成批量公开检索并记录 2D 证据；国际区交互检索可辅助使用 `eplan_dataportal_api_find_parts` / `search_parts` / `get_part`。
2. **库写入前强制备份**：查询本机库优先用 `eplan_parts_db_query` / `count` / `get_part`；任何写入（`eplan_parts_db_create` / `update`、`eplan_partsmanagement_import`）前必须遵循 [Data Portal 与部件库规范](03-dataportal-sync.md)，先执行 `eplan_backup_masterdata` 生成独立 `.zw6` 备份并严格按 `PartNr + Variant` 精确键匹配。
3. **人工认证下载边界**：调用 `eplan_dataportal_add_to_download_list` 返回需用户登录或交互状态时，交由使用方本人在 EPLAN 界面完成下载与关闭窗口，不尝试自动点击弹窗。

### 阶段 3：隔离副本、代表回路与在线脚本

1. **强制隔离副本**：任何写操作前均通过 `eplan_scratch_project_create` 创建隔离副本并用 `eplan_live_set_target_project` 锁定，**禁止直接在生产原工程试画**。
2. **代表回路与批量执行**：常规建页、放符号、插宏、自动路由连线、电缆与端子定义优先采用 MCP 原生工具（`eplan_live_create_page`、`eplan_live_place_symbol`、`eplan_live_insert_macro`、`eplan_live_connect_pins_routed`、`eplan_live_place_cable_definition`、`eplan_live_assign_cable_connections`、`eplan_live_place_terminal`、`eplan_live_batch`）。
3. **高阶 API 三步纪律**：涉及 [API 实战手册](05-eplan-api-playbook.md) 中的高阶对象操作时，通过 `eplan_script_run` 严格按 `compile_only=true` → `dry_run=true` → 隔离副本正式执行 的顺序推进；复杂多步修改尽量合并进同一脚本事务，减少往返与重绘次数。

### 阶段 4：连接更新、独立回读与双重门禁

1. **更新与自动检验**：依次执行 `eplan_generate_connections`、`eplan_generate_cables`、`eplan_update_reports`，再通过 `eplan_live_read_connections`、`eplan_live_read_terminals`、`eplan_live_read_terminal_jumpers`、`eplan_check_project`、`eplan_live_read_check_messages` 与只读脚本 [interruption_audit.cs](../runtime/eplan-mcp-scripts/interruption_audit.cs) 核对模型完整性。
2. **视觉与发布门禁**：通过 `eplan_live_render_page` 或 `eplan_export_pdf_project` 输出图纸，再用 `scripts/qa_pdf_visual.py` 检查截断、重合与跳转覆盖，最后配合 `eplan_backup_project`、`scripts/package_release.py`、`scripts/inspect_release.py` 与 `scripts/privacy_audit.py` 完成发布归档校验。

---

## 四、 EPLAN 2027 原理图拓扑避坑与 C# 脚本速查

### 1. 原理图拓扑与防串电 / 防断链清单

1. **面对面引脚禁止同行直放行内 `BP#4`**：相邻器件（如多台变频器左右端子）在同一 Y 坐标面对面排列时，直接放入行内水平断点 `BP#4` 无法阻断 EPLAN 水平自动连线，极易导致相邻器件横向串电。**做法**：先在引脚外侧放 90° 转角（`SPECIAL/CO#0` 右+下 或 `SPECIAL/CO#1` 右+上）借助无引脚侧实现物理隔断，再上下引出断点或接入母线。
2. **非星形中断点（`IsStarSource = false`）必须偶数成对闭环**：同名非星形中断点在 EPLAN 中按页/列顺序执行 1:1 配对；若全项目总数为奇数，末端断点会静默落单（属性 `24300` 为空且电气脱链）。每次 `eplan_generate_connections` 后可运行只读审计脚本 [interruption_audit.cs](../runtime/eplan-mcp-scripts/interruption_audit.cs)，确认 `passed == true`（零奇数非星形组、零落单断点、零页边越界）。
3. **页边断点安全边距**：在 A3（420 mm 宽）等横向图框中，右向断点 `BP#0` 靠近右框（如 `x > 395`）易造成跨页关联参考被右框线裁切；左向断点 `BP#4` 需为左侧 `页.列` 文本预留足够边距（通常建议 `x >= 16` 至 `30`，具体以实测图框为准）。
4. **母线布设前先做走廊坐标摸底**：批量引线或平移文本避让前，可运行一次只读脚本 [corridor_inspect.cs](../runtime/eplan-mcp-scripts/corridor_inspect.cs)，一次取回目标页矩形走廊内的断点、符号、显示文本与线段坐标，减少反复渲染返工。

### 2. EPLAN 2027 在线 C# 脚本常见 API 陷阱速查

| 场景 | 实测可用写法 | 常见编译 / 运行误区 |
| :--- | :--- | :--- |
| **`eplan_script_run` 入口签名** | `public static object Run(ScriptContext ctx)`，复用 `EplanMcp.Eplan` 辅助类 | 写成 `Run(Project project)` 导致宿主签名校验失败 |
| **获取放置符号名称与变体** | `sr.SymbolVariant?.Parent?.Name` 与 `sr.SymbolVariant?.VariantNr` | 直接访问 `sr.SymbolName` 或 `sr.Name`（触发 `CS1061`） |
| **读取子属性放置与文本内容** | `placement.PropertyPlacements`（`PropertyPlacement`）；`TextBase.GetDisplayString()` | 访问不存在的 `SubPlacements` 或只按具体 `Text` 类读取 |
| **读取中断点关联参考** | `PropertyReader.Read(ip, 24300)`（主参考）/ `24301`（带斜杠） | 访问不存在的 `FUNC_CROSSREFERENCE` 快捷属性 |
| **检查电气连线与图形线段** | `eplan_live_read_connections` 或 `Lines.InArea` | 误读 `SymbolVariant.Connections` / `.Graphics` |
| **PowerShell 内联运行 Python** | 落盘 `.py` 脚本或使用 here-string 管道传递标准输入 | 在双引号 `python -c "...{...}..."` 内直接写花括号引发语法冲突 |
