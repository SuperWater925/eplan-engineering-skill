# EPLAN 原生工程生成、验收与发布

先确定用户要审阅设计页、修订原生工程还是发布全套报表。工程接口、实际连接和选型以该项目资料为准。样页提供图面组织、图框、端子、原生属性与功能分区。连接及端口回读、原厂检查、PDF 视觉与跳转、关闭重开、归档恢复分别记录实跑状态。

## 建立工作基线

- 明确实际 EPLAN 构建、许可、项目根、图框与配置版本、用户批准的源工程和写入范围。在线操作定向到约定实例，离线操作使用独立副本，`.elk` 与同名 `.edb` 成对处理。不直接编辑 EPLAN 二进制数据库。模板、共享主数据、在用部件库和旧发布均单独核对授权与写入影响。
- 移交项目先比对发布 ZIP、SHA256 清单和已解压工作副本。发现工作副本漂移时并存保留。使用经核验的归档恢复到新区做语义对比，保存差异。哈希一致支持字节完整性，当前连接和外部资源解析需用原生回读验证。
- 先静态预检安装、平台目录、API 程序集、部件库与桥接源码。按安装附带 API XML 核对签名及 x64 宿主。历史独立宿主采用 x64 .NET Framework 4.x、STA、Starter AssemblyResolver、`app.Init("Basic", false, false)`，引用已安装的 Systemu、Baseu、DataModelu、HEServicesu、MasterDatau、AFu 和 Starteru。编译、初始化、许可和加载项目分别验证，正式发布包仅保存应用侧源码及所需证据，不复制官方程序集。
- 首次适配目标构建时，用副本 `OpenMode.ReadOnly`、`upgradeIfNeeded=false`，验证 `IsReadOnly` 后导出少量原生数据和样页。只读路径不保存、不重生成。核对读图、最小可写对象、导出、重开与失败处置后再进入批处理。项目占用或升级提示出现时记录状态，并换隔离副本定位。
- 审阅生成器入口及内部写入。名称为 `export` 的入口也可能独占打开、安装图框或写主数据。旧工具中硬编码的模型路径、原型、字体、分页、渲染器、权限判断与目标目录需要逐项核对。XML 快照中旧机绝对图片路径迁移后可能失效，从隔离副本重新采集解析位置，保留旧证据。

```powershell
python scripts/preflight_env.py --config "<本地配置.json>"
python scripts/inspect_intake.py --workbook "<项目输入.xlsx>" --strict
```

详见[制图参考规范](01-drawing-standards.md)、[输入表规范](02-excel-intake-schema.md)和[部件库同步](03-dataportal-sync.md)。

## 从同功能样页到整批原生图

用 `create-seed <source.elk|.zw1> <empty-output-dir>` 在独立目录裁出种子。通过 `--keep-pages` 保留原型页，`--forms` 可引入当前安装中实际存在的表单。后续复用种子副本。手工复制工程时，在副本同目录保存 `eplan-working-copy.json`，以 `{"schemaVersion":1,"approvedWorkingCopy":true,"project":"working.elk","source":"../original.elk"}` 记录授权和原工程，`create-seed` 自行写入授权凭据。

`generate-pages <working.elk> <project-spec.json> <report.json>` 从项目规格生成 24 V、电机伺服、工业网络、集中 I/O 和安装板。按 `--pages` 或 `--cabinet` 限定范围。替换现有页须在该页规格明确 `replaceExisting`，缺证据时保留已存在页面。默认归档生成前的工程，已有可用回退基线时可用 `--no-backup`。宏偏移可用 `--macro-cache` 复用。生成报告列出未解决的接点、图形、尺寸等条件，按真实回读核验每个选中页。[工程规格示例](../templates/project-spec.example.json)

1. **对照同功能样页。** 优先定位原生完整页名、页面类型、比例、对象及属性排列，PDF 用于视觉对照。项目输入确认实装清单、订货号、最新 I/O 与网络表、保护和安全方案。只有地址或安装位置的输入按预留处理，采购整块备件与实装设备分别计数。原厂资料确认接点、极性、NC 和屏蔽。
2. **打通代表回路。** 在工作副本复用同功能母版原生对象，按准确型号和用途放置多线宏、网络外形宏或安装板 2D 宏。清理继承的部件号、设备标识、地址、文本、引用和父子关系。以原生端点和动态属性实现部件实显、布局与报表数据。遇到宏缺失按分级补齐，保持原部件身份，未知资料入待核清单。
3. **生成受影响页与整批页。** 代表回路失败时修选型、对象映射、针脚拾取、分支生成、束线构造器或布局，再重生成同类页。保持每次输出独立版本和生成证据。按来源页、输入记录和用户批准范围列覆盖清单，区分新页、同步修改和未修改的历史部分。
4. **保存并独立回读。** 运行原生连接更新后保存副本，关闭重开并从实际模型读取连接、部件和报表。已存函数关联连接可能重复，也可能缺少工程级数据，使用 `DMObjectsFinder.GetConnections` 导出函数身份、全局针脚、源/目标端和连接属性。留存对象级差异及每页验收结果。

| 代表页 | 建议校核 |
| --- | --- |
| 主进线、配电和 24V | 实际供电段与 N/PE、一页一电源左右分配、真实桥接与保护、供电组与跨页接点 |
| PLC、现场回路与安全 | 模块接点集中、真实端子组与地址、公共端极性、每路反馈、独立 STO 与跨页回路 |
| 2D 网络总览与详页 | 同柜卡片边线 `NWB1CPPO` 直连、详页 `Overview`、`20301` 双向引用、跨柜端点与原生电缆 |
| 伺服和电液驱动 | 双端 `19072` 一致、抱闸与编码器针脚依手册、相邻束线封闭、动态部件号 |
| 安装板与柜门 | 真实 `PAGE_SCALE`、原生 `PAN`/非主 `PANP`、`RT=6` 布局及四列嵌入式清单 |

原生束线变体、端口偏移、图例项号、宏清理、端子排进报表等实现细节见[API 实战手册](05-eplan-api-playbook.md)。

### 五类标准页示范

把示例规格复制到实验目录。使用零页、与正式工程隔离且已授权的工作副本，将 `project.frame` 设为实际安装的 A4 横向图框。在规格旁放置经核验的 `local-macros/xb008-schematic.ema`，使用精确 SCALANCE XB008 的 RT=1 F 变体。安装板按规格使用 RXG12BD、EM DT16 和 XB008 精确部件的 RT=6 A 变体，先检查本机派生宏、部件编号和绑定。例图中的接线按随附手册说明复核后再移植。[示例规格](../templates/project-spec.example.json)

~~~powershell
EplanApiLauncher.exe generate-pages working.elk demo-spec.json generation.json
EplanApiLauncher.exe verify-all working.elk verification
python scripts/qa_pdf_visual.py verification/project.pdf --overrides demo-visual.json --workers auto --output visual.json
~~~

`demo-visual.json` 基于示范图框实测的图形区。更换图框后按 PDF 左上角坐标重测内框。`generate-pages`、`verify-all` 和视觉检查各自返回 0 才可记录为通过。示例图的保护与安全逻辑仍需按实际设备和整机设计验证。[示范视觉配置](../templates/project-spec.example-visual.json)

## 原生回读门禁

`verify-all <project.elk> <out-dir>` 在一次只读开工程后共享页和连接数据，生成 `inspect.json`、`audit.json`、`probe-panel.json`、`project.pdf` 和 `verify-all.json`。用 `--tasks` 选择子项，汇总保留任务耗时和退出码。用 `verify-panel-form <project.elk> <out.json>` 回读嵌入式表单、PAN/PANP 项号及说明列绑定。

以生成后保存的原生模型进行核验。下列计数是验收指标名，按项目实施器导出。记录检查分母、异常所在页和完整对象/针脚身份。备用接点豁免须源自实装清单或图面标注。

| 门禁 | 通过条件和证据 |
| --- | --- |
| 主电缆 | `zeroConn=0`、`dupMainCables=0`。每根实装主电缆只有一个主定义，回读预期芯数和两端，核对各阀与网络主副段、成品线附件及物料计数 |
| 导线与端子 | `openBrkPins=0`、`singleSideTerms=0`。逐只核验所有应接断路器引脚、非备用端子两侧、桥接、实际电位和回线 |
| 中断点和安全 | `unpairedIP=0`。两个实连点用普通点对点，三点以上的同一母线或安全广播由唯一星形源指向各支路。控制信号按原页码代号加信号名，真实连通与双向页格同时验证，STO 两通道保持独立 |
| 网络和 I/O | 拓扑与详页 `FUNC_PLCPAIRCROSSREFERENCE`（`20301`）成对，回读网口实际端点、物理网线、站/IP。I/O 针脚、模块顺序、地址、功能文字与设计输入一致 |
| 元件、部件与电缆 | 实装主器件与成品电缆绑定准确部件，图面实显 `FUNC_ARTICLE_PARTNR[1]`（`20100[1]`），器件位置代号与 `Name` 一致。电缆 `FUNC_CABLETYPE`、`FUNC_CABLELENGTH` 和芯数与采购和原生报表一致。排除线色覆盖真实芯号及旧区段或旧规格残留 |
| 布置与报表 | 真比例 `PAN`/非主 `PANP` 完整，回读尺寸、有效二维图形、图例 `20450` 和动态 `FUNC_TEXT/20011`，`MacroBox=0`。四列清单的行、项号、功能和类型号与对应放置对象一致。按已批准的扩展方式校核 PLC 和各远程 I/O 排右侧的连续空间，有空位时分排避让。核对网口器件同排集中和短跳线实际路径 |

原厂检查开启本次适用的方案和项目范围，保留检查输出并归档差异。不得用虚接、模糊匹配或人工补表制造通过。长体量项目可逐批修正后集中做完整回归。发现连接与图面不一致时回到原生生成或接线逻辑，复验受影响的关联页和报表。

## PDF 渲染、逐页目检与跳转

局部审图时，`export-pdf --pages` 接收逗号分隔的完整原生页名。PDF 检查用 `--workers auto` 按 CPU 与页数分片，`--workers 1` 保持串行以便复核。同一输入的报告始终按页码排序。

- 正式 PDF 从工程内有效的原生图框导出，启用 `Export.DegreeOfColor.Color`。如预览用外部矢量框与图体拼合，应记录其来源及与原生正式图框的区别。将 PDF 矢量转换为新 `.fn1` 时，记录来源、缩放、图层及动态属性映射，按授权导入并嵌入工程。A4 输出校核纸面比例，原生图框的逻辑坐标可保持其已验证尺寸。
- 读取当前活动 PDF 方案并枚举可用方案。`pdfExport.schemeName` 为 `auto` 时优先用当前活动方案，必要时选宿主实际的默认方案。暂存所选方案的原始设置，应用 `SimplifiedJump=true`、`GenerateDevicePages=false`、`LinkToEvaluationDescription=true`、`LinkToFuncDescription=true`。在 `finally` 恢复设置。扫描设计页、安装板和嵌入式清单的 `/Widget` `GoTo` 及实际页目标。目标为 `PagesWithJumps == totalPages`（批准范围内的设计页），同步检查越界、死跳和往返。安装板可能先跳同页清单再到原理图，须用交付阅读器实点两段。PDF 二次合并后重查跳转、书签、页尺寸和目标顺序。
- 每页高清渲染可用 PyMuPDF 约 180 dpi 或 `Matrix(2.6, 2.6)`。计算内图框内文字和路径的联合包围盒，参考 `|dX| ≤ 8 mm`、`|dY| ≤ 10 mm`，常规 `≥ 8 mm`、满页 `≥ 6 mm`。检查 `leftClip=0`、重合扫描阈值 `0.05`、自绘标注 `overlaps=0` 与安装板/柜门宏轮廓 `paths_width_gt_0.8pt=0`。按实际图框、渲染坐标和合法叠放定义扫描范围，避免把框线、原生触点或真实节点误判。
- 人工逐页查看 24V 左右分配与无不必要交叉、触点镜像、外壳边线端口、交换机铭牌、断路器与插座引脚、线号和端子号、防竖线穿字、标题栏及短虚线框。普通线号约 0.5 mm、网线约 2.1 mm 贴边，长标签受限时 90° 竖排。核查 `/2` 走线忠实于 `/1` CAD 路径，复核 PLC 与远程 I/O 扩展区域、网口同排布置、布局图形比例、递归残留元数据、图例项号和施工语言。典型页可做 A4 试印。留存自动报告、逐页目检清单和关键页截图。

## 设计审图与全套原生发布

### 设计审图

设计审图可由 `build_design` 等独立入口生成设计页和可点击 PDF，保留 `/800` 与 `/805` 上的原生四列嵌入式清单。先在 EPLAN 表格编辑器基于默认三列 `F18_005` 另存项目表格，保留原有动态列，增加读取 `PANP.FUNC_TEXT`（`20011`）的**部件/功能说明**列，调整表头和宽度。四列统一为 **行数｜设备标识符｜部件/功能说明｜类型号**。写入放置对象功能文本，导入定制 `.f18`，用 `Reports.CreateEmbeddedReport` 选实际 `PAN` 生成清单，再按原生项号复核。设计迭代可暂缓独立报表页。若需先验证 `F18_001` 独立箱柜器件布局清单，在隔离副本运行验证。

### 全套发布

在经授权的独占工作副本上运行 `build-reports`，更新连接并从工程模板生成报表。用 `--forms` 给出已安装的正式表单文件名。安装板缺原生嵌入式清单且具备适用模板时，宿主按实际安装板补生成。命令可同时导出全彩可点击 PDF、完整项目备份和基础项目。`--verify-restore` 需要 `--backup-zw1`，在临时目录恢复后核对页面和报表标识。

~~~powershell
EplanApiLauncher.exe build-reports working.elk release --forms F10_001.f10,F14_001.f14,F18_001.f18 --export-pdf --backup-zw1 --base-zw9 --verify-restore
python scripts/package_release.py --release-dir release --output-zip release.zip --release-name v1.1.0
python scripts/inspect_release.py --release-dir release --archive release.zip
~~~

打包器从独立快照生成 UTF-8 清单，排除 `.lck`、`.flk`、`.slk`、`.xlk`，拒绝不安全路径、链接、官方程序集和调试符号。归档采用固定条目时间和排序。相同内容、版本和清单日期生成相同的 ZIP，可用 `SOURCE_DATE_EPOCH` 在不同机器固定日期。打包自检通过后再独立核验。若源目录仍有活动锁，独立核验继续提示关闭工程。[打包脚本](../scripts/package_release.py) · [发布核验](../scripts/inspect_release.py)

用 `Generate.Connections` 更新连接，按已嵌入工程或批准导入的正式表格和方案调用 `Reports.CreateReportsFromTemplates`。先生成非目录报表，再生成目录。删除或替换旧报表属于重建操作，仅对授权发布副本执行。下列 14 类为完整原生发布基线，实际页数由设计和报告范围决定。

| 原生类型 | 结果 |
| --- | --- |
| `TitlePage` | 封面 |
| `TableOfContents` | 目录 |
| `TerminalLineupDiagram` | 端子排接线图 |
| `TerminalConnectiondiagram` | 端子连接图 |
| `InterconnectDiagram` | 电缆连接图 |
| `PlugConnectionDiagram` | 插头连接图 |
| `PartsSumList` | 部件汇总 |
| `PLCDiagram` | PLC 接线/点位图表 |
| `PLCCardOverview` | PLC 卡总览 |
| `StructIdentifierOverview` | 结构标识总览 |
| `CableOverview` | 电缆总览 |
| `TerminalStripOverview` | 端子排总览 |
| `ConnectionList` | 连接清单 |
| `PanelLayoutCaption` | 独立箱柜器件布局清单，常用 `F18_001` |

保存同状态的原生工程对、PDF、完整项目备份 `.zw1`、基础项目 `.zw9` 和适用的工程主数据。图片采用工程内资源及受支持的项目相对引用。发布前在不同新目录分别恢复 `.zw1`、从 `.zw9` 新建并用工程内模板重生成报表。分别关闭重开并回读页面、函数、真实端点、地址、部件、图框、图片、配线和报表来源，对比源发布快照。检查恢复工程日志和导出。核验静态清单、ZIP 和安装依赖可运行以下命令。

```powershell
python scripts/inspect_release.py --release-dir "<发布目录>" --manifest "<清单.json>" --archive "<发布.zip>"
```

正式清单记录相对路径、大小及 SHA256，版本记录包含来源、日期、影响页和复核人。发布证据记录原生运行版本和时间，分享前检查私有路径、个人凭据和第三方商业程序集。跨版本复制配置后仍需对本次构建实测。

## 评估 asckye/eplan-mcp

公开源码历史评估范围为 v0.6.0 和 main 提交 `038aba3755ddffe68e5d3ea40761b2cf7afea38e`。以下是该源码快照能力，接入按所用提交、目标 EPLAN 和宿主实际验收。

| 实现 | 可复用场景 |
| --- | --- |
| `EplanDrawingReader` | 读页面、符号、文字、函数和原生连接 |
| `EplanMacroInserter` | 用 `Insert.WindowMacro` 选择表达、变体、位置和值集并回读新增对象 |
| `EplanDeviceSymbolPlacement.Plc` | 放置原生 PLC 与端子，绑定卡、插头、地址及功能文本 |
| `EplanConnectionCreator` | 建原生中断点及读对端引用，按项目映射中断点、电位、信号和线号 |
| `EplanReportCreator`、`EplanReportUpdater` | 生成及更新原生报表，由项目指定表格、方案和范围 |

公开实现见[固定提交的适配器](https://github.com/asckye/eplan-mcp/tree/038aba3755ddffe68e5d3ea40761b2cf7afea38e/src/EplanMcp.Bridge.Eplan/Adapters)。

评估的部件功能覆盖配置库查询、XML 导入与项目同步。其导入计划按料号分类，回读数量与料号存在性，XML 导入可能在失败前部分写入。精确变体、Data Portal 登录会话的完整资源下载、宏图依赖、备份试还原和全库回读仍由[部件库同步流程](03-dataportal-sync.md)控制。[导入实现](https://github.com/asckye/eplan-mcp/blob/038aba3755ddffe68e5d3ea40761b2cf7afea38e/src/EplanMcp.Bridge.Core/Operations/PartImportExecuteOperation.cs)

所审版本把 2026 标为 Verified、2027 标为 Expected。通用 `eplan_api_try` 在 v0.6.0 与所审 main 快照都有 `major != 2026` 门槛，专用工具另有实现。main 的图框比例和列边界支持与发布包不同，`GenerateSchematic` 对既有表达的保留应单测。先在目标 2027 实例的授权副本验证只读、母版宏放置、PLC 集中点与现场急停、跨柜动力中断点、报表、保存重开及失败恢复，再引入通过的接口。[版本代码](https://github.com/asckye/eplan-mcp/blob/038aba3755ddffe68e5d3ea40761b2cf7afea38e/src/EplanMcp.Host/Bridge/EplanVersions.cs) [通用 API 门槛](https://github.com/asckye/eplan-mcp/blob/v0.6.0/src/EplanMcp.Bridge.Core/Operations/ApiTryPlanOperation.cs) [v0.6.0 发布说明](https://github.com/asckye/eplan-mcp/releases/tag/v0.6.0)

## 可选协同：Canary-ECAD/eplan-mcp 与 EPLAN 2027 桥接

若本地运行中的 EPLAN Electric P8 2026/2027 实例需要交互式隔离试画或在线执行 Roslyn C# 脚本，可在不改动本仓库内置 `runtime/eplan-api-kit` 流水线的前提下，选配基于 MIT 项目 [Canary-ECAD/eplan-mcp](https://github.com/Canary-ECAD/eplan-mcp) 并针对 EPLAN 2027.0.3 做过性能优化与沙箱加固的 [chen888100-cmd/EPLAN-MCP-Skill-v2027](https://github.com/chen888100-cmd/EPLAN-MCP-Skill-v2027) 分支。

- 五阶段协同分工、沙箱/事务回滚边界及实测基线见 [EPLAN MCP 协同桥接](07-eplan-mcp-bridge.md)。
- 配套的两支 EPLAN 2027 纯只读审计脚本（中断点成对闭环与页边裁切审计、单次走廊图元抓取）见 [MCP 只读脚本](../runtime/eplan-mcp-scripts/README.md)。
