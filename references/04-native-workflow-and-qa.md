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

## 旧图重绘的源图清单

第一遍按源图逐页建立 `source-manifest.json`，包括原理图、网络页、安装板，以及同页内全部功能模块、驱动轴、I/O 站、阀组、端子和主回路。把源文件及版本、页号或区域、稳定的设备和回路身份、关键端点和目标页映射一同记录。空白页、目录、底图或不适用功能也登记分类。保留拆页、合页和改号前后的稳定映射，缺资料的项仍计入分母，并将字段在原生属性和缺口清单标为 `待核`。

批准后固定清单与源文件版本。生成后，用 `scripts/check_source_coverage.py --help` 确认当前构建的输入接口，使用该清单、已审批的页计划和独立原生回读核对源图 100% 的覆盖。逐项核对模块、设备及回路、端点、实际页类型和放置。只有目标页名或图形对象的匹配不能证明电路覆盖。发现缺项时回到生成器修复，更新回读与覆盖报告。

## 全新设计缺 R01 时的二选一分流

全新工程设计（模式 B）若用户尚未提供正式 R01 Excel 工作簿且未明确指定节奏，开工前应先请用户二选一（支持交互选择卡片的客户端优先弹窗选择，纯文本环境输出 1/2 选项）：

1. **先核对 R01 再出图**：先生成 R01 草案与关键待定清单，确认后再进入原生出图与验收。
2. **先出设计审图版图纸再核对**：先生成 R01 草案、未定项标 `待核`，直接产出完整 `design-review` 原生工程与可点击 PDF 供审图迭代；正式 `full-release` 仍须闭合 R01 与 BOM 对账。

用户已提交正式 R01 或已明确要求先审表/先出图时直接执行，避免多余打断。

## 从同功能样页到整批原生图

用 `create-seed <source.elk|.zw1> <empty-output-dir>` 在独立目录裁出种子。通过 `--keep-pages` 保留原型页，`--forms` 导入已审核的 `.fNN` 表单。用 `--frame COMPANY.fn1` 设置工程默认图框，按需加 `--apply-frame` 同步应用到保留页。图框来源为种子已嵌入的图框或本机 EPLAN 已配置的图框主数据目录。开工前查验公司模板所需的报表定义、表单及实际生成页。手工复制工程时，在副本同目录保存 `eplan-working-copy.json`，以 `{"schemaVersion":1,"approvedWorkingCopy":true,"project":"working.elk","source":"../original.elk"}` 记录授权和原工程，`create-seed` 自行写入授权凭据。

### 无旧工程时从基础模板冷启动

先在新电脑运行 `install-skill.ps1 -Clients all -RunSetup`，用匹配的 EPLAN 安装和许可证准备 CLI。以下流程可在没有企业母版、已部署部件库或 Data Portal 宏时使用。[安装与配置](06-config-and-sync.md)

1. 用 `create-seed --from-eplan-base` 在空输出目录新建隔离工程，也可提供可用的 `.zw9` 基础模板。传入 `--frame templates/frames/STANDARD_IEC_A4_LANDSCAPE.fn1 --apply-frame` 和 `--forms templates/forms/STANDARD_PANEL_4COL.f18`。按需给 `--author`、`--company` 传入项目值。根据 `seed-report.json` 确认输出 `.elk`，回读随工程保存的图框、表单和标题栏。
   当前版本需要升级旧 `.zw9` 时，CLI 调用 EPLAN 原厂升级动作处理临时副本，成功后在 `seed-report.json` 记录 `baseUpgraded: true`。
2. 针对该 `.elk` 运行 `sync-articles`，用公版目录为识别出的器件补齐 `project.Articles` 中的真实毫米尺寸、类型号、订货号及详细 `RT=6` `.ema`。直接运行 `generate-pages` 时也会自动补齐已有公版记录中的缺项。按精确部件和变体回读宏与部件属性，再核对 `/800` 嵌入式清单第 4 列“类型号”。
3. 缺交换机的 Data Portal 原理图宏时，运行 `create-2d-macro --representation schematic --category switch`，按已核实的外形和端口规格生成 `RT=1` 工业 2D 交换机面板 `.ema`。把报告中的 `switchPortAnchors` 用于 `AutoNetwork` 页规格，并用该宏生成和回读代表网络页。[原理图宏与锚点](05-eplan-api-playbook.md)
4. 代表页通过后用 `generate-pages` 完成全部审定规划页。对所有安装板核对器件和表单，保留独立原生回读、原厂检查及 PDF 门禁证据。

### 设计审图与生产发布

两档均以已审核的 `project-spec.json` 核对规划页。新设计从 R01 正式行、精确查号和项目 `parts.local.json` 生成规格。旧图重绘另外使用已审源图清单和源页映射。

- `design-review` 交付实际原生工程、全部规划设计页、实装箱柜的 `/800` 原生 `PanelLayout` 和交互 PDF。安装板须包含 `PAN`、`PANP` 和四列嵌入式清单。
- `full-release` 增加原生目录和部件汇总。有端子须交付端子排接线图、端子连接图和端子排总览。有电缆须交付电缆总览和电缆图。有 PLC 须交付 PLC 图表和 PLC 卡总览。完成 `.zw1` 恢复、`.zw9` 新建重刷与重开、BOM 对账和静态发布核验。

~~~powershell
python scripts/release_gate.py --project project.elk --plan project-spec.json --launcher runtime/local-bin/EplanApiLauncher.exe --output-dir review --delivery-mode design-review --eplan-check eplan-check.json --source-manifest source-manifest.json
python scripts/release_gate.py --project project.elk --plan project-spec.json --launcher runtime/local-bin/EplanApiLauncher.exe --output-dir delivery --delivery-mode full-release --workbook intake.xlsx --eplan-check eplan-check.json --source-manifest source-manifest.json
~~~

总门禁从独立副本取证。原生审计以 `--plan` 检查遗失设计页。PDF 根据原生页索引筛选跳转检查范围，拒绝自环和失效目标。报告统一写入 `release-gate.json`。缺少必备页、原生报表、交互跳转、配套文档或恢复证据均会阻断交付。

- 使用原生 `PANP` 放置安装板器件，使用原生四列嵌入式 `ReportBlock` 生成清单。严禁拿 `G.Rectangle`、`G.Line` 或 `G.Text` 手绘器件和设备表，也严禁用“其余 XX 件详见汇总表”截断。容量不足时按真实柜号分柜或用原生安装板续页。手绘替代和截断由 `fakeGraphicPanelOrLegend` 拦截，越框由原生几何门禁检查。
- 使用原生 IEC 符号绘制断路器、接触器、继电器、电机、电磁阀、按钮、指示灯和传感器。空白 `Blackbox` 替代标准器件时，`blackboxStandardDeviceAbuse` 记录页和位号。电源、驱动、PLC、网络设备及复杂接口可使用对应的黑盒表示。复杂接口可在已审核规格的 `blackboxInterfaces` 填写完整 `page`、`tag`、`partNumber`、`role` 和 `pins`。支持 `encoder-interface` 与 `multi-pin-interface`，逐项核对至少四个已连接的原生针脚。既有 R05 标杆的旧接口以已验收的确切部件、位号和原生连接拓扑核验。
- **硬性交付回执契约**。实际运行 `release_gate.py`，核对 `release-gate.json` 退出码为 `0`，逐页查看 `png-review/` 中的高清 PNG 后才宣布图纸完成。最终回复列出退出码、原生设计页数与连接数、`/800` `PANP` 数量与覆盖率、EPLAN 原厂 `Error` 计数和高清 PNG 视觉复核结论。发现缺口时如实报告，修复后重新取证。

`generate-pages <working.elk> <project-spec.json> <report.json>` 执行对应的原生页族生成器。按 `--pages` 或 `--cabinet` 限定范围。替换现有页须在该页规格明确 `replaceExisting`，缺证据时保留已存在页面。默认归档生成前的工程，已有可用回退基线时可用 `--no-backup`。宏偏移可用 `--macro-cache` 复用。生成报告列出未解决的接点、图形、尺寸等条件，按真实回读核验每个选中页。[工程规格示例](../templates/project-spec.example.json)

### 双引擎的输入和验收

12 类标准工业页使用 `compile_intake_to_spec.py --layout-mode auto` 与 `EplanApiLauncher.exe generate-pages`。布局模式由规格各页的 layoutMode 字段决定。

超出声明式模板的回路，以 `EplanSchematicDsl` 实现可复现的项目构建器，由 `EplanApiLauncher.exe run-builder` 在隔离授权工程副本执行。提交源码、版本、输入、依赖、已核对页清单、生成日志与恢复点。回读和验收从相同的 `release_gate.py` 入口完成。构建器输出的自检可辅助定位，验收仍使用独立原生回读和正式 PDF。混合工程使用同一规划和逐页归属，保证新一轮生成和报表更新保持页、器件及端点身份稳定。[构建器使用方法](05-eplan-api-playbook.md)

R05 多页参考由 `templates/project-spec.r05-reference.json`、`examples/r05-builder-example.cs` 与 `examples/r05-reference/README.md` 提供规格、构建器和复现顺序。

### 原生几何与声明式自动布局

在有实际图框的种子页上，用 `probe-geometry` 回读尺寸、有效绘图区和栅格。按需指定已安装的符号库、符号和变体，核对原生引脚序号、方向、相对插入点偏移以及外形框。探测仅在隔离副本打开工程和临时测量符号。`drawingBounds` 为实际边线可证实的工作区，缺少这个字段的测量值时先选定可探测的图框。

~~~powershell
EplanApiLauncher.exe probe-geometry seed.elk geometry.json --page '=DEMO+c09/20' --library IEC_symbol --symbol FA2 --variant 0
python scripts/compile_intake_to_spec.py --workbook intake.xlsx --layout-mode auto --parts-overrides parts.local.json --output project-spec.json
~~~

`--layout-mode auto` 对已规划页选用声明式布局。接线关系完整的 R01 24 V 条目可直接形成同柜电源、同组正向保护和负载回路，目录条目的 `autoPower` 提供经核对的 `pinEvidence`。伺服电缆可将正式接口行匹配到已审定的原生符号和确切成品线束型号。其他回路使用已审核的连接、宏和尺寸覆盖项补全。页名、标题、型号、保护或接线证据缺失时，继续处理报告中的 `unresolvedItems`。

在每个受支持页的规格中设定 `layoutMode: "auto"`。填入实际设备、原生符号变体、完整引脚号和拓扑，省略页面坐标及 `wireRoutes`。生成器在实测工作区内布置，回读原生针脚后连线或生成原生电缆并验通。图框容量不足时按报告拆页。省略 `layoutMode` 或设为 `explicit` 时，继续使用经过审定的显式规格。

| 页型 | 自动模式输入 |
| --- | --- |
| `powerPages` | `powerTopology` 的正负源端及正向保护端，`branches` 的 0 V 与 24 V 成对负载。可用 `returnTerminal`、`positiveTerminal` 声明真实 XT 双侧接点，或以 `segment` 和相配的跨页中断点延续三级编号。单页单源。[可运行规格](../templates/project-spec.example-auto-power.json) |
| `servoPages` | 每根经核实的原生束线分别列出 `harnesses`，提供每芯 `from`、`to`、线芯号和端子名。填写 `driveId`、`motorId`、STO 证据和适用时的两条独立 `stoChannels`。抱闸、进线和网络分别使用 `brakeFeeds`、`powerFeed` 和 `networkPorts`。 |
| `plcModulePages` | `points` 逐点填写端子、方向、定义组和定义 ID。用 `plcTopology.routes` 连接实读现场端点或成对中断点。备用通道用 `spare` 和 `spareEvidence`，已核实公共端母线用 `plcTopology.commonRails`。 |
| `networkPages` | 经核实的端口和电缆数据。交换机页最多 16 条链路，`macroPorts` 标识回读端口，`switchPortAnchors` 提供经测量的宏局部偏移、方向和证据。允许无交换机的直连链路。跨柜主干在两侧使用同一 `trunkTag`。 |
| `panelPages` | 实测底板宽、高、比例及 RT=6 实体尺寸。`rails` 设置层和设备次序，`deviceGapMm` 指定实体间距。可用 `wireDucts`、`drawRails`、`cabinetMarginMm` 和 `alternateLegendSide` 补齐安装要素。用 `reserves` 设置 I/O 预留和经审核的嵌入式清单。 |
| `acPowerPages`、`motorPages` | `/10–/19` 交流进线与配电、`/50–/99` 直启与变频。分别提供经审核的端子、相线、N/PE、器件和 `circuitTopology.routes`。 |
| `fieldPages`、`safetyPages`、`operatorPages` | `/200–/599` 现场机构、`/600–/699` 安全回路、`/700–/749` 操作与显示。拓扑列出实际端点、线号、现场阀电缆及安全通道证据。 |
| `overviewPages`、`doorPages` | `/1` 引用核实的机械 DXF，`/2` 列设备、动力及弱电路径。 `/805` 提供柜门开孔 DXF、与实体板的实测配准、RT=6 器件以及四列嵌入式清单。 |

先在单页隔离副本按 `setup.ps1` → `compile_intake_to_spec.py` → `generate-pages --pages` → `verify-all` → `qa_pdf_visual.py` 执行完整闭环。原生开路、整器件悬空、越框、缺少设计页描述或单页多独立 24 V 电源为硬失败。确认新页原生连线数大于零、规定的端点均实际导通，且 PDF 检查通过后，再扩大生成范围。禁止以未经校核的手填坐标、零散 API 写入或一次性批量绘图绕过门禁。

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
| 代表回路完整性 | `openDevicePins`、`floatingFunctions`、`outOfFramePlacements`、`missingPageTitles`、`multiplePowerSuppliesPerPage` 均为 `0`。用 `nearMissPins` 给出的原生毫米偏移定位差一点对齐的端点 |

原厂检查开启本次适用的方案和项目范围，保留检查输出并归档差异。将实际检查结果导出为 JSON，至少包含 `countsBySeverity.Error` 整数，可置于 `result` 中。不得用虚接、模糊匹配或人工补表制造通过。长体量项目可逐批修正后集中做完整回归。发现连接与图面不一致时回到原生生成或接线逻辑，复验受影响的关联页和报表。

### 五项反退化硬门禁

源图待核属性写入 `pendingProperties` 或 `pendingArticles`。用 `mechanicalDrawing` 映射 /1–/9 的机械总览或已有原生安装件的 /805 柜门，核对原生图元数量。电路功能块须回读实际器件与导通。

~~~powershell
python scripts/check_source_coverage.py --source-manifest source-manifest.json --inspect verify/inspect.json --output coverage.json
~~~

两条引擎路径、两种交付档位一致。以 [默认规则](../rules/default-drawing-rules.json) 的 `antiDegradationGates` 和下列工程证据复核，原厂检查、独立 API 回读和视觉验收分别登记。

| 要求 | 通过证据 |
| --- | --- |
| 原生页型与连通 | `/10–/799` 原理图和网络页的原生类型及实际连接满足范围要求，`PageType=Graphics` 和 `render-dxf` 死图阻断交付。 |
| 真实项目内容 | 计划和（模式 A）源图清单的设备、回路、端点与独立回读一致。3 元件样页及其他演示页不得顶替项目实际回路。 |
| 原生端子和安装板 | 零连线悬空端子数为 0，每个实装柜的 `/800` 均有实际 `PAN/PANP` 和清单。以该柜已审应装物料和端子排身份为分母，匹配实际放置并去重后作分子。每柜默认至少 90%，保留遗漏项和位置明细。2–3 个器件的空壳页不能冒充完整布置。 |
| 全量扩展 | 代表页通过后扩展到 100% 计划及源图映射页，完整比对缺失、重复和异常页。单页终点只适用于用户明确委托的单页样版。 |
| 最终版复验 | EPLAN 原厂检查 Error 为 0，保存方案、范围、项目版本及输出。各柜安装板覆盖率对账通过。高清 PNG 逐页目检或高密几何门禁完成修正与复验，保留正式 PDF 的双向跳转和同版证据。 |

## PDF 渲染、逐页目检与跳转

局部审图时，`export-pdf --pages` 接收逗号分隔的完整原生页名。PDF 检查用 `--workers auto` 按 CPU 与页数分片，`--workers 1` 保持串行以便复核。同一输入的报告始终按页码排序。

纯文本模型使用 PDF 报告的 `repairHints` 定位空页、近空页、越框对象、叠字与缺失跳转。报告的 PDF 毫米坐标以未旋转页面左上角为原点。调整原生放置时使用 `audit` 或 `probe-geometry` 的项目坐标。PDF 路径数量用于发现视觉异常，端点是否实际导通以原生连接回读为准。

- 正式 PDF 从工程内有效的原生图框导出，启用 `Export.DegreeOfColor.Color`。如预览用外部矢量框与图体拼合，应记录其来源及与原生正式图框的区别。将 PDF 矢量转换为新 `.fn1` 时，记录来源、缩放、图层及动态属性映射，按授权导入并嵌入工程。A4 输出校核纸面比例，原生图框的逻辑坐标可保持其已验证尺寸。
- 读取当前活动 PDF 方案并枚举可用方案。`pdfExport.schemeName` 为 `auto` 时优先用当前活动方案，必要时选宿主实际的默认方案。暂存所选方案的原始设置，应用 `SimplifiedJump=true`、`GenerateDevicePages=false`、`LinkToEvaluationDescription=true`、`LinkToFuncDescription=true`。在 `finally` 恢复设置。扫描设计页、安装板和嵌入式清单的 `/Widget` `GoTo` 及实际页目标。目标为 `PagesWithJumps == totalPages`（批准范围内的设计页），同步检查越界、死跳和往返。安装板可能先跳同页清单再到原理图，须用交付阅读器实点两段。PDF 二次合并后重查跳转、书签、页尺寸和目标顺序。
- 每页高清渲染可用 PyMuPDF 约 180 dpi 或 `Matrix(2.6, 2.6)`。计算内图框内文字和路径的联合包围盒，参考 `|dX| ≤ 8 mm`、`|dY| ≤ 10 mm`，常规 `≥ 8 mm`、满页 `≥ 6 mm`。检查 `leftClip=0`、重合扫描阈值 `0.05`、自绘标注 `overlaps=0` 与安装板/柜门宏轮廓 `paths_width_gt_0.8pt=0`。按实际图框、渲染坐标和合法叠放定义扫描范围，避免把框线、原生触点或真实节点误判。
- 人工逐页查看 24V 左右分配与无不必要交叉、触点镜像、外壳边线端口、交换机铭牌、断路器与插座引脚、线号和端子号、防竖线穿字、标题栏及短虚线框。普通线号约 0.5 mm、网线约 2.1 mm 贴边，长标签受限时 90° 竖排。核查 `/2` 走线忠实于 `/1` CAD 路径，复核 PLC 与远程 I/O 扩展区域、网口同排布置、布局图形比例、递归残留元数据、图例项号和施工语言。典型页可做 A4 试印。留存自动报告、逐页目检清单和关键页截图。

### 多轮高清 PNG 验收

1. 从隔离授权副本导出代表页 PDF，用 `python scripts/qa_pdf_visual.py verification/project.pdf --render-dir verification/png --output verification/visual.json` 同时生成逐页 PNG 和量化报告。先确认实际内框、镜向、标题栏、符号针脚、进出线及页间去向。
2. 联合 PNG、`repairHints` 和原生毫米坐标定位密集区。确认字线避让、可读间距、无裁切和叠字、走线零非必要交叉、安装板比例与扩展区、图例清单及实际跳转。用 `--dense-pages` 标出密集页 PDF 页序。纯文本模型逐页以高密几何和原生回读闭环，记录每一处修复前后的计数和具体页。
3. 回到生成规格或构建器源码修正，重生成受影响页和关联页，再导出同版本的 PNG，重复检查直至异常归零。全量生成及原生报表完成后重新导出全部设计页，完整复查原生连接、原厂 Error、安装板放置、报表、可读性和跳转。为最终交付保存页序映射、修复记录和同版本报告。

## 设计审图与全套原生发布

### 设计审图

设计审图可由 `build_design` 等独立入口生成设计页和可点击 PDF，保留 `/800` 与 `/805` 上的原生四列嵌入式清单。先在 EPLAN 表格编辑器基于默认三列 `F18_005` 另存项目表格，保留原有动态列，增加读取 `PANP.FUNC_TEXT`（`20011`）的**部件/功能说明**列，调整表头和宽度。四列统一为 **行数｜设备标识符｜部件/功能说明｜类型号**。写入放置对象功能文本，导入定制 `.f18`，用 `Reports.CreateEmbeddedReport` 选实际 `PAN` 生成清单，再按原生项号复核。设计迭代可暂缓独立报表页。若需先验证 `F18_001` 独立箱柜器件布局清单，在隔离副本运行验证。

### 全套发布

在经授权的独占工作副本上运行 `build-reports`，更新连接并从工程模板生成报表。用 `--forms` 给出已安装的正式表单文件名补齐缺失的报表。缺页或缺表返回 `2`，`--allow-incomplete` 只用于明确标注的中间迭代。命令可导出全彩可点击 PDF、完整项目备份和基础项目。`--verify-restore` 恢复完整备份，`--verify-base` 从基础项目新建并重刷报表。两个副本各自重开并比较页面及报表标识。

~~~powershell
EplanApiLauncher.exe build-reports working.elk release --plan project-spec.json --forms F10_001.f10,F14_001.f14,F18_001.f18 --export-pdf --backup-zw1 --base-zw9 --verify-restore --verify-base
python scripts/package_release.py --release-dir release --output-zip release.zip
python scripts/inspect_release.py --release-dir release --archive release.zip
~~~

打包器从独立快照生成 UTF-8 清单。发现 `.lck` 即阻断，保留 EPLAN 数据库所需的 `.flk`、`.slk`、`.xlk`。总门禁只在自己建立且已关闭的副本内，凭独占读取和 EPLAN 数据库签名排除空闲标记文件。归档采用固定时间和排序。相同内容、版本和清单日期生成相同 ZIP，可用 `SOURCE_DATE_EPOCH` 固定日期。通过后使用 `inspect_release.py --delivery-mode` 核查已打包的原生、视觉和恢复证据。[打包脚本](../scripts/package_release.py) · [发布核验](../scripts/inspect_release.py)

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
