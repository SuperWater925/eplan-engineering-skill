# EPLAN Electric P8 API 实战手册

本手册记录 EPLAN Electric P8 2027.0.3.27481 原生连接回读与 PDF 渲染复核中观察到的行为。EPLAN 2025.0.3 的原生报表与归档恢复有独立验证基线。移植到 2025 或其他构建时，请用目标版本的 API 文档、符号库和代表回路复核本文参数。文中的辅助函数名用于解释实现步骤，可映射到自己的生成器。

先用项目覆盖模板确定环境相关值。`symbolLibraries` 和 `layers` 记录项目实用的库和图层，`drawingFrame.innerBoxMm` 记录实测图框内框，`masterData` 记录宏子目录、表格和母版页，`pdfExport.schemeName` 控制 PDF 方案选择。下文的设备型号、位置代号、符号库、图层和毫米数是对应样例的验证证据。移植时保留原生对象、连通和报表机制，按目标安装及样页重新确认这些值。[制图覆盖模板](../templates/project-standard-overrides.example.json)

初始化后，`EplanApiLauncher.exe` 可直接调用 `inspect`、`audit`、`probe-panel` 和 `export-pdf`。通用工具库供工程生成器复用。项目的母版、符号库、报表和选型由实际输入指定。[初始化及 CLI](06-config-and-sync.md)


---

## 声明式生成与 EplanSchematicDsl

无旧工程时，用 `create-seed --from-eplan-base` 或可用的 `.zw9` 基础模板创建隔离工程，传 `--frame templates/frames/STANDARD_IEC_A4_LANDSCAPE.fn1 --apply-frame`、`--forms templates/forms/STANDARD_PANEL_4COL.f18`，按需传 `--author` 和 `--company`。空部件库环境中先向该工程运行 `sync-articles`，将公版器件的毫米尺寸、类型号、订货号和详细 `RT=6` `.ema` 写入 `project.Articles`。`generate-pages` 也会自动补齐已有公版记录中的缺项。用 `verify-panel-form` 核对 `/800` 的四列形式，并在原生回读和 PDF 核对第 4 列“类型号”的实际值。[基础模板冷启动](04-native-workflow-and-qa.md)

对标准页先用 `compile_intake_to_spec.py --layout-mode auto` 生成审定规格，再运行 `generate-pages`。复杂非标电路用 `EplanSchematicDsl` 编写 C# 项目构建器。先核对目标构建的帮助和 `examples/r05-builder-example.cs`，再按 `EplanApiLauncher.exe run-builder` 的参数合同传入隔离授权工程副本和构建器。若已安装的启动器仍来自早期版本，先从含该命令源码的版本运行 `setup.ps1 -Rebuild`，再确认帮助输出。与 `templates/project-spec.r05-reference.json` 同步核对页身份、输入、原生符号变体、实测针脚和回路端点。复现顺序和多页验收基准见 `examples/r05-reference/README.md`。

~~~powershell
EplanApiLauncher.exe --help
EplanApiLauncher.exe probe-geometry working.elk geometry.json
EplanApiLauncher.exe verify-all working.elk verification
python scripts/release_gate.py --project working.elk --plan project-spec.json --launcher runtime/local-bin/EplanApiLauncher.exe --output-dir review --delivery-mode design-review --eplan-check eplan-check.json --source-manifest source-manifest.json
~~~

构建器按页依次建立原生对象、实际连接及跨页中断点，再独立回读。批量前在代表页验证解析、授权副本身份、实际连通和几何，记录修正并扩展全部目标页。两条路径均以 `release_gate.py` 为最终入口，全面核对规划页、原厂检查、原生报表和可交互 PDF。[原生工作流及验收](04-native-workflow-and-qa.md)

## 一、原生束线融合画法（`StrandConnector`，`COST` + `TST` + `TS` + `CABDL`）

成品航插和多针预制线束可将中段画成一股粗黑束线，两端标明一一对应的 `接头序号:信号`。伺服带抱闸动力线、伺服编码器线和电液伺服编码器线的每根实连芯都应保持原生导通并进入自动报表。

### 1.1 实测确认的 `SPECIAL.sdb` 束线符号变体表

| 符号名 | 变体 | 物理端口方向与用途 | 适用位置 |
| :--- | :---: | :--- | :--- |
| `SPECIAL:COST` | `v0` | 薄线**向上** + 粗束**向右**（左侧封口 `└`） | 上分束排**最左端**（`i == 0`） |
| `SPECIAL:COST` | `v4` | 薄线**向上** + 粗束**向左**（右侧封口 `┘`） | 上分束排**最右端**（`i == len - 1`） |
| `SPECIAL:COST` | `v6` | 薄线**向下** + 粗束**向右**（左侧封口 `┌`） | 下分束排**最左端**（`i == 0`） |
| `SPECIAL:COST` | `v2` | 薄线**向下** + 粗束**向左**（右侧封口 `┐`） | 下分束排**最右端**（`i == len - 1`） |
| `SPECIAL:TST` | `v0` | 薄线**向上** + 粗束**向左/右** | 上分束排**中间各芯**（`0 < i < len - 1`） |
| `SPECIAL:TST` | `v2` | 薄线**向下** + 粗束**向左/右** | 下分束排**中间各芯**（`0 < i < len - 1`） |
| `SPECIAL:TS` | `v0` | 全粗 `┬`（左/右粗进，**粗向下**引出干线） | 顶部合股干线入口 `(trunkX, yTop)` |
| `SPECIAL:TS` | `v2` | 全粗 `┴`（**粗向上**接干线，左/右粗分出） | 底部合股干线出口 `(trunkX, yBot)` |

> **相邻束线横向串接。** `TST` 左右均有开放粗端口，若相邻两根电缆（如 `W1` 与 `W2`，或电液伺服 `50W1/50W2/50W3`）处于同一水平 `Y`，EPLAN 会把相邻两束横向连成一整条粗线并串乱芯数。首尾用 `COST`（`v0/v4`、`v6/v2`），使同一水平线上的相邻束线各自封闭，再回读两束的导通关系。
>
> **`TS` 变体方向。** `TS v0` 是 `┬`（粗向下），`TS v2` 是 `┴`（粗向上）。若反放，EPLAN 无法形成干线，`totalConns` 直接归零。

### 1.2 双端束线连接点代号与全芯自动路由规则

- **原生属性。** `StrandConnector.Properties.STRANDCONNECTOR_DESIGNATION`（属性 ID `19072`）。
- **双端一致。** 上下两端对应的 `StrandConnector` **必须写入完全一致的字符串**，EPLAN 的 `new Generate().Connections(P, true)` 才会自动将该芯经由单根粗干线路由导通，并自动归属到干线中段横跨其上的主电缆 `SPECIAL:CABDL`（`KindOfWire == "Cable"`）。
- **推荐格式 `<接头针号>:<信号名>`**（字高 `1.4 mm`，偏移 `(0.7, ±1.8)`，在 `8 mm` 最小线距下仍有 `>3 mm` 清晰留白）：
  - **汇川 `S6-L-B107` 6Pin 前出线（MS1-R 系列伺服电机手册 P148/P152 表 5-1）**：`5:BK`、`6:BK`、`4:U`、`3:V`、`2:W`、`1:PE`（严守无极性/极性待核，不臆造 `+/-`）；
  - **汇川 `S6-L-B111` 20-18S 9 位航插（MS1-R 系列伺服电机手册 P148/P153 表 5-2）**：`C:BK`、`E:BK`、`B:U`、`I:V`、`F:W`、`G:PE`；
  - **汇川 `S6-L-P124 / P121` CN2 6Pin 编码器（MS1-R 系列伺服电机手册 P150/P155–156 表 5-5/6/7）**：`1:+5V`、`2:GND`、`5:PS+`、`6:PS-`、`SH`（`CN2:3/4` 留空 NC；底端对准电机 `E5/E6/E1/E2/E7` 或 `EG/EH/EA/EB/EJ`）；
  - **汇川 `ES680-P10` 电液伺服编码器（核对 ES680-P10 接线资料）**：`1:PS+`、`2:PS-`、`7:+5V`、`8:GND`、`5:PT-`、`9:PT+`、`SH`（底端对准 M23 `10/7/16/9/4/14/15`）。
- **干线芯数斜杠与两端插头简注。** 在 `(trunkX, yMid)` 处放置 `CABDL` 主电缆定义线（显示位号 `20010` + 原生部件号 `FUNC_ARTICLE_PARTNR[1]` + 功能文本 `20011`），上方画短斜杠标明总实连芯数（如 `6/`、`5/`、`7/`），干线上下口紧贴简注两端插头形态（如 `柜侧针型线端` / `6Pin 前出线插头`、`CN2 6Pin成品插头` / `7Pin 前出线插头`）。

### 1.3 隐形单芯定义点 `CDPNG` 放置位置避坑

- 在束线上分束单芯短段的柜内侧放置隐形 `SPECIAL:CDPNG` 并写入 `CDP_CON_WIRENUMBER` 与 `CONNECTION_WIRENUMBER`。例如样页使用 `yTop + 6` 躲开现场 `LocationBox`。定义点落到现场框内时，`EvaluateAndSetAllVisibleNames` 会加入现场位置前缀（样例为 `+MC01`），导致名称脱离柜侧主电缆。
- 后处理 `ApplyWireColorsPost()` 判定电缆连接时，**必须同时检查 `c.Properties.CONNECTION_IS_CABLE.ToBool() || !string.IsNullOrEmpty(Safe(() => c.CableDefinitionLine.Name))`**，防止跨页引入的电缆芯（如 `0V02`、`N` 或 `PE`）被误按柜内单线复写。

---

## 二、典型页面零交叉布局

通用生成器按项目规格提取原生放置对象和可核实的直角路由，页面可重复按业务键编译。功率与端接缺口留在报告。复用 `ApplyLocationPrefixToVisibleNames`、`ValveCable`、`NormalizeWireLabelsAndColors`、`ArrangeContactImages` 和 `RenderDxfGeometry` 时传入实际页、部件、线色和坐标。`ReadDxfGeometry` 可从 ASCII DXF 的模型空间读取 LINE、CIRCLE、ARC、LWPOLYLINE 和 TEXT，`RenderDxfGeometry` 按调用方已验证的毫米比例与偏移放置。对于使用其他实体、外部参照或块定义的底图，先在 CAD 环境核对转换结果。[通用 API 源码](../runtime/eplan-api-kit)

~~~powershell
EplanApiLauncher.exe render-dxf working.elk '=DEMO+c01/805' door.dxf dxf-report.json --scale 1:10 --offset 12,8 --create-page
EplanApiLauncher.exe create-2d-macro seed.elk macro-spec.json device.ema macro-report.json
python scripts/normalize_2d_macro.py --check device.ema
python scripts/normalize_2d_macro.py --fix input.ema --output clean.ema
python scripts/normalize_2d_macro.py --from-template clean.ema --width 45 --height 100 --label XB008 --output resized.ema
~~~

`render-dxf` 的缩放和偏移作用于模型空间毫米坐标，默认为 1:1 与零偏移。新增页使用完整原生页名，写入前默认归档。已有验证回退点时可显式使用 `--no-backup`。生成后比较落图统计和真实几何。

宏规格使用 `schemaVersion: 1`、`widthMm`、`heightMm`、`label` 和可选的 `variant`、`ports`。可直接使用公版目录单个结果的 `dimensionsMm` 和 `orderNumber`。端子、指示灯和 RJ45 的实际几何可用 `kind`、`x`、`y`、`widthMm`、`heightMm`、`label` 记录。原生输出在临时工程内绘制并按 RT=6 重开核对包围盒。离线工具清理笔型、项目来源、宏框和已失效的图像。派生输出应再核对真实安装与开孔尺寸，遇到尚未识别的图元类型会报告并停止派生。[宏质检及派生](../scripts/normalize_2d_macro.py)

### C# 原生构建器

~~~powershell
EplanApiLauncher.exe run-builder examples/r05-builder-example.cs working.elk builder-report.json
~~~

构建器用 C# 5 编写，在公开类型上提供唯一的 `public static void Build(Project project, string args)`。
自定义参数由最后的 `--args VALUE` 传入。阀岛示例接受种子已嵌入的图框名，缺省为 `FN1_002`。编译错误返回 2，报告含文件、行列和诊断代码。
运行成功后用 `inspect` 独立复核保存的器件、端点与电缆芯线。

### 细节宏回退

详细宏的 `label` 用于宏说明，2D 本体保留核实的工业细节、端口标识和外形。自动安装板以原生 `20450` 项号对应四列清单。

缺精确原厂 RT=6 宏时，从实际图纸、已验证尺寸和特征生成详细原生宏。先查看当前 CLI 帮助确认 `--style` 可用，再在已授权的独立种子内运行。

~~~powershell
EplanApiLauncher.exe create-2d-macro seed.elk macro-spec.json device.ema macro-report.json --style detailed --category switch
python scripts/normalize_2d_macro.py --check device.ema
~~~

在规格中提供机身外轮廓、端口坐标和方向、已知安装孔、导轨、铭牌等特征。只录入已验证的几何。重开宏并回读 1:1 毫米包围盒与 RT=6 变体，再于原生安装板复核放置锚点、比例、线宽及清单绑定。DXF 可用于 `/1` 机械底图和 `/805` 柜门机械几何。电路和网络页保留原生连接、设备与跨页引用。

### 交换机原理图面板宏

缺少 Data Portal 交换机原理图宏时，用隔离的种子和已核实的毫米尺寸、端口及编号在本机生成 `RT=1` 工业 2D 交换机面板宏。

~~~powershell
EplanApiLauncher.exe create-2d-macro seed.elk switch-spec.json switch-schematic.ema switch-report.json --representation schematic --category switch
~~~

从 `switch-report.json` 取输出的 `switchPortAnchors`，直接填入 `AutoNetwork` 页规格。将生成的 `.ema` 用于该页的交换机图形，生成后回读端口位置与实际连接。`/800` 安装板使用同器件相应的详细 `RT=6` 宏。

### 2.1 24V 开关电源分配页（一页一电源、从上往下、正负极零交叉）

- 每台独立开关电源独占 1 页（如 `c01/20` 为 24V 电源 1，`c01/21` 为 24V 电源 2），便于后续增减电源时只增删整页。
- 电源宏居页面中上方，交流进线在顶部垂直落入；输出侧 **左侧 `-V` 直落左侧 `0V` 梳状短接端子排，右侧 `+V` 经支路断路器直落右侧 `24V` 梳状短接端子排**，两者物理左右分立 **0 交叉**。
- 梳状短接汇流排置于端子上方 `4 mm`（首端 `TOUR` 接上进线、中段 `TLRU`、末端 `Co(..., 3)` 封口不右窜），端子下方统一向下引出，挂接原生 `WN`（隐藏重复浮字、配短斜杠线色/截面标注）+ 向下中断点 `ID` + `90°` 垂向去向标签。

### 2.2 网络拓扑页（2D 实物外形图居中 + 卡片边线原生 RJ45 直连 + 起止对称原生网线）

- 居中插入交换机官方 2D 外形宏（如 西门子 SCALANCE `6GK5016-0BA00-1QB2` 对应宏，`RT=1, V=1`），并在 2D 图上各物理 RJ45 口坐标精确叠加原生 `SPECIAL:NWB1CPPO`（支持 `v0` 上 / `v1` 左 / `v2` 下 / `v3` 右四向出线）。
- **卡片边线原生 RJ45 直连（EPLAN 2027 实机验证）**
  - 同柜与现场设备卡片边线直接嵌入对端设备的原生 `SPECIAL:NWB1CPPO`（设 `f.ManualPlacementType = DocumentTypeManager.DocumentType.Circuit;`）：左侧卡片右壁放 `v3`（朝右出线）、右侧卡片左壁放 `v1`（朝左出线），引脚位于卡片边框线上，网口图标内嵌卡片内侧 `4 mm`；注意 **`ShowProp` 偏移坐标以 `f.Location` 为原点**（`v3` 在 `pin - 4mm`，`v1` 在 `pin + 4mm`），因此引脚代号（`20022`）与自动交叉引用须设为 **`dx = ±6.0 mm`** 才能精准落在卡片外侧 `2.0 mm` 净空处、零压边框！
  - 详页设备（`/100` PLC、`/700` HMI、`/106` 串口网关、`/107` 通信模块、`/120` 远程站、`/50` 伺服、`/205` 扫码枪、`/210` 电子秤、`/705` 上位工控机等）上的配对 RJ45 网口设 **`f.ManualPlacementType = DocumentTypeManager.DocumentType.Overview;`**，彻底取消悬空向上的 `PNxxx` 中断点！
  - **双向交叉引用必须显示 `FUNC_PLCPAIRCROSSREFERENCE`（属性 ID `20301`）**：因为 `NWB1CPPO` 属 PLC/总线端口，Overview 态网口的 `20300`（`FUNC_CROSSREFERENCE`）为空，唯有 **`20301`** 在 Multi-line（`/105`）与 Overview（详页）双方均 100% 自动输出精确成对页格（如 `/105.2:A` ↔ `/100.1:B`）并生成原生可点击 PDF 跳转热区（详页 `v0` 网口向上放 `dy = +5.8 mm` 距插口顶边留 `1.8 mm` 净空）。
  - **PLC 宏框边线网口嵌套重名**：CPU 等 PLC 设备盒顶边贴放 `NWB1CPPO` 时，`NameService.EvaluateAndSetAllVisibleNames()` 可能因包围盒微重叠 `0.2 mm` 触发继承重名（如 `-100PLC1-100PLC1`）；放口时须设 `f.VisibleName = ""`，并在 `EvaluateAndSetAllVisibleNames` 后执行重名校验清理，确保与 `/105` 的 `Name` 完全一致以激活 `20301` 双向引用。
  - **`XCB005` 宏内竖排矢量铭牌防穿线**：西门子 `6GK5005-0BA00-1QL1` 对应宏的面板右侧的竖排 `SCALANCE XCB005 SMART` 为矢量折线图元（非 `G.TextBase`），仅过滤 `TextBase` 无法清除；需按坐标区间清理该矢量文字图元或调整 `P3/P4` 出线路径，实现真正零穿字。
- **跨柜与全量原生网线（`CABDL` + 起止对称直读命名）**：
  - 仅跨柜主干（如 `PNc02`/`PNc03`）保留成对跨柜中断点；全工程全部物理网线与伺服级联跳线均建原生 `CABDL`（以原生属性 `20010` 实显，取代手绘静态斜杠）：
    - 本柜直出：`-105W_<起点页+器件+端口>_<终点页+器件+端口>`（如 `-105W_105SW1P1_100PLC1X1P1`）；
    - 跨柜主干：`-105W_<源柜>_<源页+器件+端口>_<目标柜>_<目标页+器件+端口>`（如 `-105W_c01_105SW1P4_c02_105SW1P1`，小车柜线明确标拖链级工业以太网线；异柜副段 `isMain = false` 指向同一主电缆，位号主体避免额外的 `+` 或 `-` 以免破坏 IEC 81346 解析）；
    - 伺服级联：`-<主页>W3_<起点页>SD1CN4_<终点页>SD1CN3`（`CN3`/`CN4` 成对统一 `NWB1CPPO`，空间紧张时 90° 竖排）；
  - 供电端子按实际订货号和手册核对。已核示例 `X80` 的映射为 `1=GND→PE、2=M→0V、3=L+→24V`。
- **异类/异位独立设备严禁拼页**：PLC 主站（`/100`）与柜门触摸屏（`/700`）、串口网关+标签机（`/106`）与现场网口扫码枪（`/205`）、柜内 24V 通信模块（`/107`）与现场上位工控机（`/705`）及现场电子秤（`/210`）按所采用的本地号段各自成页，器件号随新页号同步联动。

### 2.3 全主器件与成品电缆图面显式展示原生部件号

- 使用统一封装 `ShowPart(Function f, double dx, double dy, double height, JustificationType just)` 展示动态属性 **`FUNC_ARTICLE_PARTNR`（属性 ID `20100`，Index `1`）**，禁止手写静态型号文本。
- 另购配套附件（如汇川 `INO.S6-C6` CN1 DB15 接插套件）作为主驱动器第二 `ArticleReference` 挂接，并在驱动框内标注配套说明，确保 BOM 计数与采购明细 100% 吻合。

---

## 三、EPLAN Electric P8 2027 API 实测避坑清单

1. **现场位置框内左侧辅功能吞掉主电机位号**：当 `YB` 抱闸（辅功能 `x=40`）位于主电机（主功能 `x=72`）左侧时，`NameService.EvaluateAndSetAllVisibleNames()` 按从左到右规则会清空主电机 `VisibleName`。**解决**：在 `EvaluateAndSetAllVisibleNames` 之后，按所用标识规则筛选主电机，比如旧构造器使用 `f.IsMainFunction && fn.EndsWith("M1")`，再用 `f.VisibleName = fn.Substring(fn.IndexOf('-'))` 恢复短名。按本参考规范出版时，从完整标识同时恢复实际 `+位置` 前缀，并回读主辅功能身份。
2. **官方多线宏嵌套命名（`-20PS1-20PS1`）**：插入 `.ema` 窗口宏后，先 `DeepUnGroup()`，先命名主功能并 `AdjustVisibleName`，对其余子功能务必**先清空 `f.VisibleName = ""` 再赋主设备完整 DT**，并回写原针脚名。
3. **EPLAN 2027 白底色表 `ColorId` 与隐身白线坑**：在 `Export.DegreeOfColor.Color` 白底 PDF 导出下，实测 `G.Pen` 色号对应以下 RGB。**`0` = 纯黑 `(0,0,0)`**、`4` = 亮青 `(0,1,1)`、`5` = 纯蓝 `(0,0,1)`、`7` = 深灰/黑、**`8` = 纯白 `(1,1,1)`（白底不可见）**、`14` = 暗红 `(0.5,0,0)`、`134` = 深青 `(0,0.5,0.5)`。在白底上，`8` 会使建筑柱、分区框和走廊折断线隐去。建筑辅助线和框线可用 `7` 或 `0`，电控柜和弱电用 `134`，主动力可用 `14`。`G.Text` 可能继承图层颜色，仅改 `t.Pen` 色号通常不改变文字颜色。默认 IEC 模板验证使用蓝色 `EPLAN108`，按实际模板核 `layers.textExample`。
4. **裸导线自动生成杂乱 `"BU"` 浮字**：向无 `CDP` 的连接直接写 `CONNECTION_WIRENUMBER` 会触发 EPLAN 自动生成可见 `CDP` 并在图面散落大量 `"BU"` 浮字；后处理中检测到原先 `!hadCdp` 时，将其 `SymbolVariant` 切换为 `SPECIAL:CDPNG` 并 `ClearProps(cdp)`，报表数据 100% 保留而图面零杂字。
5. **水平左入口中断点左框裁切**：`SPECIAL:BPIN:v2`（左入口向右延伸）的默认标签会向左越过图框 `x < 10.5`；必须重置属性位置至箭头右侧（`x + 2.5, TopLeft`），彻底做到 `leftClip = 0`。
6. **继电器触点镜像（`ContactImage`）防压框/防重叠**：对 `KA1` 线圈显式设置 `ci.AutoAlign = false; ci.Location = new PointD(x, y)` 落入指定空白带；对 `QT16` 等 15 路密排继电器采用奇偶双层交错（如 `y=86` 与 `y=64`，同层间距 `48 mm`）实现 `overlaps = 0`。
7. **标题栏工程名防换行跨线**：`PROJ_INSTALLATIONNAME` 超过约 22 个中文字符会在实测 A4 图框右下角触发换行压线。按目标图框和字体量测，保证项目标题单行显示。
8. **PyMuPDF 视觉门禁与 PowerShell 脚本注意**：
   - Python 自动检测脚本独立落盘执行（`python -X utf8 script.py`），避免 PowerShell 内联 `python -c` 剥离引号及 `>` 写出 UTF-16；
   - 渲染每页 PDF（`dpi=180` / `Matrix(2.6, 2.6)`）同步检测 `leftClip == 0`、敏感阈值 `> 0.05` 重合扫描与 `WidgetGoTo` 100% 覆页检查，并对每张渲染 PNG 执行人工目检后再交付；
   - 新版本输出按独立版本号归档，不覆盖旧版，且不自动弹出 `explorer.exe`。
9. **端口贴边、右侧入卡中断点左置与线号防穿字**：
   - **PLC/HMI 网口防悬空**：`NWB1CPPO` 端口中心须落于黑盒顶边 `boxTop + 4` 处无缝贴合虚线框，PLC 端口文字收于盒内，HMI `X1` 移至端口左上方避开 `SIEMENS` 字样；
   - **交换机右侧入卡水平中断点（`HR`）**：增加 `labelLeft: true` 模式，令右侧 `▶` 箭头紧贴右信息卡左框线 `2 mm`，名称与跨页引用向右对齐向左延伸，彻底消除悬空断档及与 `现场 CAT6`/`柜内 CAT6` 撞字；
   - **全图导线线号（`WN`）按走向侧偏**：`ApplyWireNumbers()` 区分 `horiz`（置导线上方）与垂直导线（置导线左/右侧），彻底杜绝垂直导线竖穿线号数字；
   - **严禁孤立未配对中断点与误设 `labelOnly`**：审核脚本强制断言 `unpairedIP == 0`；凡真实跨页连线（如 `/20`→`/30` 馈线）禁止设 `labelOnly=true`，确保显示实时页格交叉引用；
   - **插座引脚序与电磁阀/按钮文字避让**：`IEC_symbol:XU` 导轨五孔插座的物理引脚自左向右实测为 **`Pin 1 (x) = L`、`Pin 3 (x+8) = N`、`Pin 2 (x+16, 带接地栏) = PE`**（不是 `L/PE/N`！），顶部 220V 母线必须严格按 `L / N / PE` 对应 `x / x+8 / x+16` 才能真正实现零交叉，同时显式显示引脚号；电磁阀位号放线圈左侧避开三角形阀体；按钮/钥匙开关标签左移 `-9.0 mm` 避开 `E--` 操作机构。
   - **PE 端子原型（`ProtoTermPe`）多属性重叠清理**：克隆原生 `ProtoTerm` / `ProtoTermPe` 时默认 `UseLocalPropertyPlacements == false`，且 `ProtoTermPe` 自带 `20024/20025/20027`（`ST 2,5-PE / 2.5 mm²`）与端子号 `20030` 叠字；务必先调用 `SwitchLocalPropertyPlacements(true)`，再只保留端子号 `20030`（向左偏 `2 mm` 避开竖线）并移除其余多余属性。
   - **`G.Pen` 参数序陷阱与自绘 `RT=6` 2D `.ema` 细线规范**：`Eplan.EplApi.DataModel.Graphics.Pen(Int16 nColorId, Int16 nStyleId, Double dStyleFactor, Double crdWidth, SByte nEndType)` 中**第 3 参是 `dStyleFactor`（线型比例）、第 4 参才是 `crdWidth`（线宽）**。写反会导致 `3.0 mm` 粗黑杠。`A414="L"` 会继承线宽，默认 IEC 模板示例 `EPLAN100` 为 `0.35 mm`（PDF 实测 `1.002 pt`），项目按 `layers.geometryExample` 核对。自绘 `RT=6` 宏存入 `masterData.custom2dMacroSubdir` 指定的子目录。与原厂 2D 宏对齐使用 **`A414="0" A415="L" A416="0"`**（PDF 实测 `0.003 pt`），并执行 PyMuPDF 视觉门禁 `paths_width_gt_0.8pt == 0`。
   - **中断点 `IsStarSource` 与奇数端断路/死跳根因**：① **2 点（1 对 1）跨页连线**（单相辅电 `4L1/4L2/7L1/7L2`、跨柜主干网线及双电源独立 24V 支路 `24V0101..`/`24V0201..`）严禁设 `IsStarSource = true`，必须用点对点中断点确保 100% 双向直跳；② **≥3 点（1 对多）集中主电源母线与安全广播**（`/10` 的 `1L1/1L2/1L3/N/PE`、`+b02/10` 3 点 `PE` 及 `/600` 双路 `STO01/STO02`）**源头必须设 `IsStarSource = true`**（`SHOWALLCROSSREFERENCES = false`）——实测若对 ≥3 点母线误用 `star: false`，EPLAN 会把多点中断点强行两两配对（`(1↔2)`、`(3↔4)`），导致前后段失去贯通且奇数端（第 3/第 5 路如 `c03-60QF1:1`、`+b02/105` `PE`）直接断路悬空！设为星形源头后所有支路均真实导通并可一键跳回 `/10` 主开关。
   - **`IEC_symbol/FA2` 16mm 极距 vs `FA3` 8mm 极距**：`IEC_symbol/FA3`（3P 断路器）引脚间距为 **`8 mm`**（`x0, x0+8, x0+16`），而 **`IEC_symbol/FA2`（2P 断路器）引脚间距实测为 `16 mm`**（`x0, x0+16`，不是 `8 mm`！）。若按 `8 mm` 把第 2 极线布在 `x0+8`，导线会从 `FA2` 两极中间空隙直穿而完全不碰 `3/4` 脚，导致双极断路器右侧悬空断路！放 `FA2` 时两端线列必须按 `16 mm` 对齐直穿 `1/2` 与 `3/4` 脚。
   - **3P 断路器（8mm 极距）接 16mm 端子排同列叠拐截断引脚**：3P 断路器下端脚位于 `x0 / x0+8 / x0+16`，若下方端子排间距为 `16 mm`（`x0 / x0+16 / x0+32`），6 脚与 2 号端子会落于同一竖列 `x0+16`。此时**必须先让外侧相（L3：`x0+16 → x0+32`）在上方 `yTop` 右拐，再让内侧相（L2：`x0+8 → x0+16`）在下方 `yBot` 右拐**；若顺序写反把内侧放上面，两枚拐角叠在同一 `x0+16` 会直接截断 6 脚并把 4 脚错拐进 3 号端子！
   - **`G.Pen(..., styleId=1, styleFactor=2.0~2.5)` 超长虚线缺口坑**：EPLAN 线型 `1` 乘上比例因子会把单段实线和空白拉长至 `40~50 mm`，在 `/150` 柜门分组框、`c01/1` 放大框及 `c01/2` 弱电并行线上表现为明显断线缺口。所有自定义虚线/虚线框一律改用等距短段拼接封装 `DashedLineC` / `DashedRectC`（推荐 `dash = 2.5 mm, gap = 1.5 mm`），视觉细密均匀且 100% 确定。
   - **`CABDL`（网线/伺服级联跳线）标签贴线原点换算 + 线号 `0.5mm` 贴边 + 元器件位置代号**：① 创建竖向或短横 `CABDL` 后，其对象原点 `c.Location` 往往不在中点，写 `ShowProp(c, 20010, ...)` 时须先将定义线缩至 `±1.6 mm`，再按 `(targetX - c.Location.X, targetY - c.Location.Y)` 换算，使网线号与敷设简注精准紧贴导线 `2.1 mm`（绝不悬空 10 mm）；② `ApplyWireNumbers()` 中普通导线号（`31011`）偏移收紧至 **`±0.5 mm`**；交换机底部 `X80` 等间距 `4~8 mm` 密集 3 针电源口左右扇出 `8~16 mm` 避免线号撞邻线；③ 在 `EvaluateAndSetAllVisibleNames()` 后统一遍历原理图功能（排除 `Cable`、`ConnectionDefinitionPoint`、`Terminal`），凡 `VisibleName` 以 `-` 开头者从完整 `Name` 提取 `+位置` 前缀拼入 `VisibleName`（如 `+c01-14QF1`、`+MC01-55M1`），同时 `/105` 交换机标题、卡片头及 `(续)` 端子排文字同步带位置代号，且所有器件左侧标注须用 `TopRight` 右对齐防止加长压符号。
   - **全工程断路器引脚与非备用端子连通性自动核验**：连接审计在常规电缆/中断点审计之外，必须基于 `DMObjectsFinder.GetConnections()` 逐只扫描全部断路器（`FA1/FA2/FA3/Q3`）所有引脚与全部非备用端子（`X2_NB/X2_PE`），强制校验 **`openBrkPins == 0`**（零悬空断路器脚）与 **`singleSideTerms == 0`**（非备用端子上下双侧均实通）；每次实图变更前先看这两个指标是否为 0，可秒杀一切隐性极距错位、拐角截断与多点母线落单问题！
   - **EPLAN 2027 真实电缆型号属性是 `FUNC_CABLETYPE`，绝不是 `FUNC_TYPE`**：在 EPLAN API 中 `Cable.Properties.FUNC_TYPE` 是**功能类型整数枚举**（回读恒为 `"1"`），写入电缆型号字符串会静默失效导致《电缆总览表》电缆类型列为空！所有 `CableDef` / `CableDefV` / `ValveCable` / `NativeStrandCable` / 伺服 `W3` 与审计器必须统一读写 **`c.Properties.FUNC_CABLETYPE`**（配 `FUNC_CABLELENGTH`、`FUNC_CABLEWIRECOUNT`）！
   - **单列上下串接电磁阀 `ValveCable` 建缆模式 + `CableCoreMap` 防 `WN` 覆盖芯号**：
     - 电磁阀单列回路（上端子 `y=196` → 阀线圈 `y=150` → 下端子 `y=108`，中间被现场 `LocationBox` `y=124..178` 包裹）须在上下两端点全部放完后调用 `ValveCable`：在上段柜内侧（`yTop=186`，框外）建主 `CABDL`（`isMain=true`、`FUNC_CABLETYPE="RVVP 3×0.5"`（示例值，适用于经项目校核的三芯屏蔽控制缆，采购规格变化时同步替换）、`FUNC_CABLELENGTH`、`FUNC_CABLEWIRECOUNT="3"`、芯 `"1"`，标签右偏 `x+4.2` 避开红芯号 `1` 且列 8 不碰右框），在下段柜内侧（`yBot=116`，框外）建同名副段 `CABDL`（`isMain=false`、`ClearProps` 隐藏重标、芯 `"2"`）。双段均位于 `LocationBox` 外保持柜内 DT，确保 `dupMainCables=0`、每阀 `connCount=2`、100% 进电缆总表；
     - 当电缆导线同时挂有 `WN` 线号点（如出柜回线 `0V020101`、模拟量 `51-07` 或交流 `N/PE`）时，二次 `Generate().Connections()` 会把 `WN` 的颜色 `"BU"`/`"LBU"`/`"GNYE"` 覆盖到电缆芯上！必须在建电缆芯 `CDP/CDPNG` 时同步登记 `CableCoreMap.Add((cp, core))`，在 `ApplyWireColorsPost()` 最前端先恢复每枚登记 `CDP` 的 `CDP_CON_WIRENUMBER` 与 `CONNECTION_WIRENUMBER`，再优先挑选无 `CDP_CON_DESIGNATION` 的纯电缆芯 `CDP` 并回写到 `c.Properties.CONNECTION_WIRENUMBER` 及该连接全部 `CDP` 上，确保阀缆稳显 `['1','2']`、模拟量稳显 `['1','2']`、风机稳显 `['L','N','PE']` 而图面零残留 `"BU"`！
   - **伺服菊花链跳线按 `/800` 安装板实尺区分长度**：同排紧邻驱动器之间用 `0.3 m` 超六类双屏蔽成品跳线（T568B）；跨排/跨导轨级联（如 `c01` 上下排 `AX05→AX06` `-70W3`）须识别为跨排链路并标注手工超柔 CAT6（`~1.0 m`），不可一刀切按 `0.3 m` 统计。
   - **面对面引脚严禁同行直放行内 `BP#4` + 只读走廊与中断点审计**：相邻变频器等面对面引脚处在同一 `Y` 坐标时，同行直放行内 `BP#4` 无法阻断水平自动连线并导致相邻器件横向串电，必须先在引脚外侧放 90° 转角（`SPECIAL/CO#0` 或 `SPECIAL/CO#1`）隔断再引出断点；大量布线前可用 [corridor_inspect.cs](../runtime/eplan-mcp-scripts/corridor_inspect.cs) 抓取走廊图元坐标，生成连接后可用 [interruption_audit.cs](../runtime/eplan-mcp-scripts/interruption_audit.cs) 校验零奇数非星形组、零落单断点及 `BP#0`/`BP#4` 页边安全边距。
   - **EPLAN 2027 C# API 常见成员踩坑**：读取放置符号名需访问 `sr.SymbolVariant?.Parent?.Name` 与 `sr.SymbolVariant?.VariantNr`（不可用 `SymbolName`/`Name`）；遍历子属性放置需用 `placement.PropertyPlacements`（`PropertyPlacement`），读取图形文本显示内容使用 `TextBase.GetDisplayString()`；读取中断点关联参考优先通过原生属性编号 `24300`/`24301` 读取。
10. **整页居中、90° 竖排防挤压与可读性全检门禁**：
    - **整页视觉居中与四周边距自动校验**：在 PyMuPDF 验收脚本中按实际内框位置和 `drawingFrame.innerBoxMm` 统计全部路径与文字的联合包围盒，计算 `L/R/T/B` 边距和 `dX/dY`。原则上全图目标 `|dX| ≤ 8 mm`、`|dY| ≤ 10 mm`，常规页四周边距 `≥ 8 mm`、满页密集伺服/I/O 页 `≥ 6 mm`。重点核对电源、阀、远程站、急停、HMI 和横式安装板的偏移和顶边。
    - **长中断点/功能文本/部件号横向受限时优先 90° 竖排**：跨页控制/I/O/模拟量信号中断点采用 **`原页码代号_工程信号名`**（如 `150IO1P9_ES600_RUN`、`155DO1P16_ES600_RST`、`160AI1P6_AO_PRESS`）；在密集引脚列（如 16 路 `QT16`、模拟量双通道、密集继电器/断路器列）横向放不下时，对中断点名、功能文本或部件号显式设 `90°` 竖排沿竖直导线侧展示，保持正常清晰字号，不缩成微缩字也不挤压邻列。
    - **端子排编号防骑压竖线**：端子 `:1`~`:16` 的 `PropertyPlacement` 须向左偏移约 `2 mm`（右对齐贴端子圆圈左侧），彻底避免竖直导线从两位数端子号中间穿过。
    - **2D 交换机出线防穿内部铭牌**：`SCALANCE XCB005 / XCB016` 等 2D 实物宏的网口连接须从交换机外壳左右外边缘引出，严禁水平网线横穿内部竖排铭牌文字（如 `SCALANCE XCB005 SMART`）。
    - **竖直行程开关触点图形核验**：门照明等竖直常闭行程开关须选用带完整常闭触点图形的竖直 `IEC_symbol` 符号（避免错选 `SOEND` 等无竖直图形变体导致图面退化为直通线配悬浮 `11/12`）。
    - **PLC I/O 页防接错增强**：`DT16/QT16/AM06` 等模块补标西门子端子组号（`X10/X11/X12/X13`），调整右下 `3L+/4L+` 与 `3M` 电源回线消除交叉；当同模块存在异极性公共端（如 `1M=0V` 配 PNP、`2M=24V` 配 NPN 集电极开路）时须在图面简注说明；柜门操作件与柜顶警示灯用虚线位置框与柜内继电器明确区分；单相 220V 伺服选用 3P 断路器按 2 极接入时加注 `(3P用2P)`。
    - **交付图面草稿措辞清零扫描**：验收脚本正则扫描全部设计页正文，清除“已移除占位”“待补宏一键更新”等内部改图过程话术，所有注记均为客观正式的施工/调试说明。

---

## 四、原生 2D 安装板（`/800`）、DXF 柜门图（`/805`）与原生嵌入式报表实战避坑

符号变体按工程实例缓存。安装板按部件号、部件变体、宏变体、对齐基准和宏哈希复用实际测得的原点偏差。优先移动本次新增对象并重测位置，必要时在独立的生成事务内重放。带 `--macro-cache` 时保存项目本地 JSON，跨会话继续使用同一已核实宏，宏变化后重新测量。

安装板和柜门布局均以原生 `PAN`、`PANP` 和嵌入式设备清单的实际回读为准。先对项目样板中的同类页验证比例、部件引用和报表来源。

### 4.1 保留母版安装板原型与部件 2D 宏绑定
1. **保留原生安装板原型。** 用 `NewProject()` 和 `LoadProtos()` 构建时，根据母版实际页指定 `masterData.masterPanelTemplatePage`，保留该页直至提取原生 `PAN`。缺少 `PAN` 时，EPLAN 无法识别相应安装板，独立和嵌入式清单也无相应对象可读取。
2. **在 `EnsurePart()` 与本机部件库持久化更新中写入真实目录毫米尺寸与 `RT=6` 2D 宏**：
   - 写入经原厂手册核实的 `ARTICLE_WIDTH`、`ARTICLE_HEIGHT`、`ARTICLE_DEPTH`（严禁凭估算写错尺寸，如施耐德 `C11B3TM100BZ` 属 ComPacT NSXm 为 `81×137×80 mm` 而非旧 NSX100 `105×161`，`EA9XN5210` 宽 `35.5×82×65.5 mm` 而非 `45×81`，汇川 `ES600-4T032-U1` 宽 `217×305(335)×190 mm`），并对已核验含 **`MacroFuncType="6"`（`WindowMacro.Enums.RepresentationType.ArticlePlacement`）** 变体的 `.ema` 写入 `ARTICLE_MACRO` 与 `ARTICLE_GROUPSYMBOLMACRO`；
   - **关键区分**：西门子、施耐德（RXG/XB2/OSMC/NSC100/OSMPC/XVGK）、德力西、威图、皮尔兹、菲尼克斯的 `RT=6` 2D 图形通常位于主 `.ema`（或同名 `_2D.ema`）内；明纬（`NDR-120/480_3D.ema`）与汇川（`SV660F*_3D.ema`）的 `RT=6` 2D 前视图嵌在 `*_3D.ema` 内；纯 `RT=10`（如 `SE_ACTI9_IC60_3POLE_3D.ema`）仅为 3D 宏，不可赋作 2D 宏。通过 Data Portal 中国区 API `filter[data_types]=2d_graphical_data` 可缩小 2D 候选范围，再读宏内容确认真正含 `RT=6`；
   - **原部件号不变 + 2D 宏持久化写回原库**：针对中国特供或门户缺 2D 宏的型号，按“① 门户精确原型号 → ② 同品牌同外形国际版/同系列真 `2D=True` 宏 → ③ 用户书面确认的等价 2D 宏（如德力西五孔插座 `DLX.CDB6XI510`、威图标准柜体辅件 `RIT.3238100 / 2500100 / 4127010`）→ ④ 按原厂手册精确毫米尺寸自绘带接口/指示灯细节的原生 `RT=6` `.ema` 宏”全量补齐。**严禁修改原有部件号/订货号/厂商**；将 `.ema` 固化存入系统宏目录并持久化更新回在用部件库的原部件精确变体（取得授权并先做 `.zw6` 备份和隔离试还原），实现一次补齐、后续项目永久复用。按真实手册尺寸排布后同步核查柜宽/柜深空间干涉（严禁为排版强行压窄器件尺寸）。

### 4.2 真比例 `PAGE_SCALE`、1:1mm 建图与 5 大 API 避坑点
1. **页面比例与坐标体系。** 对 `/800` 与 `/805` 设置标准工程比例 `page.Properties.PAGE_SCALE = sc`（如 `1:5`、`1:6`、`1:7`、`1:8`、`1:10`、`1:14`），原生 `PAN`、DXF 原始图元及 `CreateArticlePlacement` 均直接以 **1:1 真实毫米**输入；手写纸面辅助文字（标题/工艺要点）坐标与字高须乘 `sc`（`sx * sc`、`sh * sc`），画笔线宽（`Pen.Width`）保持物理打印毫米不乘 `sc`。
2. **`PropertyPlacement.Height` 在布局页永远是纸面毫米（绝不可乘 `PAGE_SCALE`！）**：
   - 对 `PANP` 调整原生图例项号（属性 ID **`20450`**）字高时，必须写纸面字高（如 `keep20450.Height = 1.45`，或沿用层默认 `-16002.0`）；若误写 `1.45 * scale`，在 `1:14` 柜门图上会炸成 `20.3 mm` 巨字压爆全页！
3. **各原厂 2D 宏原点偏移的 0.00mm 反算对齐法**：
   - 不同厂商 `RT=6` 宏原点不统一（西门子/明纬/汇川多为顶左原点，默认 `USER.PanelLayoutGui.Settings.Gripper = CenterLeft` 会使 2D 宏相对同排无宏器件整体下沉半个身位）；
   - **通用防坑写法**：调用 `MountingPanelService.CreateArticlePlacement(pan, pnr, "1", 0, pt, ref ap)` 前先快照 `before = new HashSet<Placement>(page.AllFirstLevelPlacements)`；放置后读取 `bb = ap.GetBoundingBox()`，计算真实中心与目标 `(xLeft/cx, yCenter)` 的误差 `(dx, dy)`；若 `|dx| > 0.8 || |dy| > 0.8`，移除本次新增的全部顶层图元（确保连同宏 `Group` 干净删净零残留）并在 `(px + dx, yCenter + dy)` 重放一次，再回读放置包围盒与导轨或 DXF 开孔中心的偏差。
4. **递归清除原厂 2D 宏嵌套微缩元数据杂字 + 原生图例项号分层从左到右顺排**：
   - 先执行 `mps.ReorganizeLegendNumbers(pan, 1, 1, NumberingDirection.Horizontal)` 建立原生项号体系；因同排器件高度不同（如主开关/PLC/交换机高于旁侧微断）常导致 EPLAN 默认按顶边 `Y` 产生跳号，**随后须按视觉排层（依中心 `Y` 聚类分排）从上到下、同排严格按左边界 `X` 从左到右重赋 `PANP` 原生属性 `20450`**（`1, 2, 3...`），并在刷新 `Reports.Update(lp)` 后核对定制四列嵌入式清单行序和原生图例项号一致；同时移除 `20010`/`20100`/`20200`/`22002` 等叠加属性，仅保留清晰不压线槽/框线/DXF 标注的原生项号 `20450`（密排继电器奇偶上下交错）；
   - **递归清净嵌套 `Group` 内 `0.5~1.5 pt` 微缩元数据杂字及 `MacroBox` 对象**：西门子 `CPU / MTP / SCALANCE / S7-200 SMART` 原厂 2D 宏常将 `.ema` 路径、`变量 A`、`安装板布局`、`Panel layout`、`<<???>>`、`202x-xx / P8 202x` 藏于嵌套 `Group` 子图元及 **`Eplan.EplApi.DataModel.MacroBox`** 对象中，仅遍历顶层或仅删 `TextBase` 仍会残留 `.ema` 微缩黑点；必须递归遍历页面全部 `Group` 子级 `G.TextBase` 彻底删除上述元数据，同时显式移除 **`pl is MacroBox`** 及指向失效本地路径的 `G.Image`。
5. **端子排 `PANP` 进入嵌入式报表的正确挂接**：
   - 端子排 `PANP` 设 `ap.Name = fullDt; ap.IsMainFunction = false;` 后会关联原理图 `TDEF`（`TDEF` 本身无部件引用）；若不显式保留其端子料号引用，嵌入式清单会整批跳过所有端子排！
   - **解法**：端子排 `PANP` 统一选用已绑定原厂 `RT=6` 端子宏的标准料号（如 `PXC.3031212`，并设 `ARTICLE_TYPENR = "ST 2,5"`），在 `ap.IsMainFunction = false;` **之后**校验 `if (ap.ArticleReferences.Length == 0) ap.AddArticleReference(pnr, "1", 1);`，并在其外围画端子排真实占宽框，既能在四列清单中每排精准列出 1 行，又不重复计入主功能 BOM。
6. **PLC 和远程 I/O 预留空间。** 有可用导轨或可调整空间时，在可扩展机架右侧保留连续模块净宽，并用虚线框标出预留区。按实际放置对象的 `GetBoundingBox()` 校核模块宽度、扩展端向、右端净空和所在导轨。先计算各排器件及扩展区占宽，再移开阻挡余量的断路器、交换机及继电器。只扩远程 I/O 的项目在各远程站排计算预留。默认参考 2–5 块模块或约 100–250 mm，复核实际模块数量和端盖。将 PLC、交换机、光纤收发器、网关及远程 I/O 耦合器优先就近同排安排，再按实际端口方向和走线核成品跳线长度。读回面板和部件放置对象的坐标并检查 PDF，确保其他器件无侵入。项目覆盖字段为 `panelLayout.plcIoExpansion`。[默认规则](../rules/default-drawing-rules.json)

### 4.3 EPLAN 原生嵌入式报表（`Reports.CreateEmbeddedReport`）与可点击跳转 PDF
1. **原生 4 列嵌入式箱柜设备清单**：
   - 选用现场可用的清单原型，实测示例 `F18_005.f18` 含 `行数 | 设备标识符 | 类型号`。在 EPLAN 表格编辑器中另存为项目表格，保留动态占位符并加 `部件/功能说明`，形成 **4 列 `.f18`（`行数 | 设备标识符 | 部件/功能说明 | 类型号`）**。将原理图主器件功能文字写入 `PANP.FUNC_TEXT`（ID `20011`），按纸面实际可用宽度对齐表头、占位符和列宽。
   - 构建时通过 `new Masterdata().AddToProjectEx(P, ...)` 导入 `masterData.embeddedPanelForm` 指定的四列表格和 `masterData.standalonePanelForm` 指定的独立表格。旧配置可继续用 `embeddedPanelReport.form` 指定嵌入表。
   - 调用 `rb.Type = DocumentType.PanelLayoutCaption; rb.FormName = "<项目四列表格名>"; reps.CreateEmbeddedReport(rb, pg.Page, new PointD(embSheetX * sc, embSheetY * sc), new StorableObject[] { pan });`，并在 `RemoveProtos()` 与 `EvaluateAndSetAllVisibleNames()` 后对全部 `PanelLayout` 页执行 `reps.Update(lp)` 刷新；
   - 彻底禁止用 `Rect`/`Line`/`Text` 手绘任何右侧清单表冒充嵌入式报表。
2. **EPLAN 2027 全彩可点击跳转 PDF 导出参数与审图注意**：
   - 导出启用 **`Export.DegreeOfColor.Color`**。先读当前活动方案并枚举宿主可用方案。匹配 `pdfExport.schemeName`，`auto` 优先当前方案，必要时使用宿主可用的默认方案。按实际方案名定位 `USER.PDFExportGUI.SCHEMAS.<实际方案名>.Data.*`，临时设置 `SimplifiedJump = true`、`GenerateDevicePages = false`、`LinkToEvaluationDescription = true`、`LinkToFuncDescription = true`，在 `finally` 恢复原设置。校验原理图、安装板 `PANP` 与清单行的原生 `/Widget` `GoTo` 跳转和 `PagesWithJumps == totalPages`。
   - 注意：当安装板 `PANP` 与同页嵌入式清单共处一页时，`SimplifiedJump` 默认跳转序为 `左侧 2D 图 → 同页右侧清单行 → 原理图`，在 Edge 等不支持 PDF JS 高亮的阅读器中点击清单行可 100% 直跳原理图；后续构建时须重点校验是否可通过导出设置让左侧 2D 图直跳原理图。
3. **纯设计审图模式 vs 全套自动报表发布**：
   - 在程序入口保留 `build_design`（设计页与同页四列嵌入式清单）和 `build`（全套原生自动报表，包含独立的箱柜器件布局清单）。可用 `verify_legend` 在隔离副本上验证项目独立清单能自动生成，原实测表格为 `F18_001`。
4. **品牌选型与外接设备核验。**
   - 8 口非网管工业交换机选型参考西门子 **`SCALANCE XB008`（`6GK5008-0BA10-1AB2`，24V AC/DC，45×100×87 mm，历史选型由 `0BA00` 切换至 `0BA10`）**；
   - 施耐德 2P 辅助或现场盒微断示例为 Acti9 `iC65N` 2P（`A9F18206` C6A、`A9F18210` C10A，36×85×78.5 mm，6 kA），三相电机类外接设备核对相制、额定与启动电流及保护配合后选型，3P D 曲线为可校核的示例（如 `A9F19310` D10A，54×85×78.5 mm）。

出图约定、版本配置和发布验收分别见[制图与配线参考](01-drawing-standards.md)和[原生工程流程](04-native-workflow-and-qa.md)。
