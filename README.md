# EPLAN Engineering Skill

[![GitHub Actions CI](https://github.com/SuperWater925/eplan-engineering-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/SuperWater925/eplan-engineering-skill/actions/workflows/ci.yml) [![MIT License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

把工业自动化电气图从资料收集推进到原生 EPLAN 工程验收。仓库提供默认制图标准、R01 Excel 模板、Data Portal 精确查号工具、EPLAN 原生运行组件和 PDF 自动门禁。

**English quick guide** · Use this skill to prepare project inputs, match public part numbers, and verify native EPLAN deliverables. See the [full English guide](README_EN.md).

## 工作流

~~~mermaid
flowchart LR
    A["同功能样页与项目规则"] --> B["R01 正式工程资料"]
    B --> C["精确订货号与 2D 外形"]
    C --> D["代表回路与原生工程"]
    D --> E["API 独立回读"]
    D --> F["PDF 渲染与跳转检查"]
    E --> G["审图版或正式发布"]
    F --> G
~~~

| 能力 | 可用入口 |
| --- | --- |
| 默认页段、位置代号、配电、PLC、束线、安装板和制图覆盖 | [默认规则 JSON](rules/default-drawing-rules.json) · [制图规范](references/01-drawing-standards.md) |
| 15 表 R01 输入、一致性检查及正式记录门禁 | [Excel 输入规范](references/02-excel-intake-schema.md) |
| 中国区和国际区精确查号、真 2D 证据、库合并与恢复约定 | [Data Portal 工作流](references/03-dataportal-sync.md) |
| 原生工程、设计审图、自动报表、备份恢复与验收 | [原生验收](references/04-native-workflow-and-qa.md) · [API 实战手册](references/05-eplan-api-playbook.md) |
| 可选本机 EPLAN MCP 实时协同与 EPLAN 2027 只读审计脚本 | [EPLAN MCP 协同桥接](references/07-eplan-mcp-bridge.md) · [MCP 只读脚本](runtime/eplan-mcp-scripts/README.md) |

## 三步开箱即用

将仓库克隆到所用代理的技能目录，并以仓库根为工作目录。在 PowerShell 中运行初始化，然后使用查号、工程输入或原生审计命令。[SKILL.md](SKILL.md)

~~~powershell
git clone https://github.com/SuperWater925/eplan-engineering-skill.git eplan-engineering
Set-Location eplan-engineering
.\setup.ps1 -InstallPythonDeps
python scripts/generate_intake_template.py --output intake.xlsx
python scripts/inspect_intake.py --workbook intake.xlsx --output intake-report.json
.\runtime\local-bin\EplanApiLauncher.exe inspect project.elk inspect.json
~~~

初始化使用 Python 3.10+，并探测本机 EPLAN。EPLAN 2027 优先使用同仓源码编译并带 SHA256 清单的自研预编译组件。部署只从使用者本机 EPLAN 安装取得必要启动库。EPLAN 2025/2026 尝试按已安装版本编译 API 工具。`.\setup.ps1 -Rebuild` 从当前源码重编译，`.\setup.ps1 -DryRun` 查看待执行计划。运行时写入本机 `runtime/local-bin/`。[一键初始化](setup.ps1) · [构建来源](runtime/prebuilt/eplan2027/BUILD_PROVENANCE.md)

模板默认带示例，使用 `--no-examples` 生成空白表。填入已核实的正式记录后，使用 `--strict` 检查表结构、正式资料和引用问题。`资料检查` 的公式由电子表格软件计算。

这些示例从技能根目录调用脚本。平时也可在任意工程目录，使用脚本的完整路径运行。环境预检和门户查号会从工作目录向上定位项目配置。[配置与多代理同步](references/06-config-and-sync.md)

## 脚本示例

~~~powershell
python scripts/partscheck_match.py --model 6GK5008-0BA10-1AB2 --brand SIE --region global --check-2d
python scripts/partscheck_match.py --workbook intake.xlsx --output parts-plan.json --region cn --batch-partscheck --check-2d
python scripts/partscheck_match.py --model NDR-120-24 --brand MW --check-2d --concurrency 6 --cache-file ../part-metadata.local.json --cache-ttl-hours 24
python scripts/query_catalog.py --brand INO --category harness
python scripts/inspect_intake.py --workbook intake.xlsx --check-refs --strict
python scripts/compile_intake_to_spec.py --workbook intake.xlsx --output project-spec.json
.\runtime\local-bin\EplanApiLauncher.exe create-seed approved-master.zw1 working --keep-pages '=DEMO+c01/1'
.\runtime\local-bin\EplanApiLauncher.exe generate-pages working/approved-master.elk project-spec.json generation.json --macro-cache ../macro-offsets.local.json
.\runtime\local-bin\EplanApiLauncher.exe verify-all working/approved-master.elk verification
.\runtime\local-bin\EplanApiLauncher.exe verify-panel-form working/approved-master.elk panel-form.json
.\runtime\local-bin\EplanApiLauncher.exe audit project.elk native-audit.json
.\runtime\local-bin\EplanApiLauncher.exe probe-panel project.elk panel.json
.\runtime\local-bin\EplanApiLauncher.exe export-pdf project.elk export.pdf
python scripts/qa_pdf_visual.py export.pdf --workers auto --output visual.json
.\runtime\local-bin\EplanApiLauncher.exe render-dxf working/approved-master.elk '=DEMO+c01/805' door.dxf dxf-report.json --scale 1:10 --create-page
.\runtime\local-bin\EplanApiLauncher.exe create-2d-macro working/approved-master.elk macro-spec.json device.ema macro-report.json
python scripts/normalize_2d_macro.py --check device.ema
python scripts/diff_bom_procurement.py --inspect verification/inspect.json --workbook intake.xlsx --output procurement.json
.\runtime\local-bin\EplanApiLauncher.exe build-reports working/approved-master.elk release --backup-zw1 --verify-restore --export-pdf
python scripts/package_release.py --release-dir release --output-zip release.zip --release-name v1.1.0
python scripts/inspect_release.py --release-dir release --manifest release/manifest.json --archive release.zip
python scripts/privacy_audit.py --root .
~~~

`--check-refs` 深查正式记录的外键、回路环和同站 PLC 地址。原生回读与 R01 可以按订货号及主电缆逐项对账。交付打包自动生成 UTF-8 清单，排除活动锁并立即复核 ZIP。静态核验汇总文件的相对路径、大小、SHA256 以及 `logs/` 中的证据。脚本退出码 `0` 表示请求的检查通过。[交付流程](references/04-native-workflow-and-qa.md) · [贡献指南](CONTRIBUTING.md) · [版本记录](CHANGELOG.md)

将示例中的母版路径、保留页和生成目标改为真实工程中的值。R01 编译保留待补项。建立工作副本后，用实物针脚和已批准样页补足规格中的路由、布局及符号。局部生成用 `--pages` 或 `--cabinet`，原生 PDF 可用 `export-pdf --pages` 局部导出。生成默认先归档，`--no-backup` 适用于已有明确回退基线的副本。性能参数与报告验收见相应指南。[工程规格示例](templates/project-spec.example.json) · [目录数据](catalog/verified-parts.json) · [原生工作流](references/04-native-workflow-and-qa.md)

## 自定义

首次复现实机五类标准页时，先按示范准备隔离 A4 工程、本机部件宏和实测图框区域，再依次运行 `generate-pages`、`verify-all` 与 PDF 视觉门禁。[实机示范步骤](references/04-native-workflow-and-qa.md#五类标准页示范)

- 将环境示例另存为项目根的 `.eplan-skill.local.json`。配置可指定 EPLAN 安装、产品变体、主数据语言目录、部件库、门户区域、品牌别名和企业 CA。相对 `projectRoot` 从配置文件所在目录解析。自动找到的用户配置和旧版技能配置若未指定 `projectRoot`，则使用当前工作目录。默认门户区域为中国区 `cn`，国际区用 `--region global`。[环境配置](config/eplan-skill.config.example.json)
- 用户未指定项目标准时，助手在开工前告知采用默认规则，并按该规则执行。项目已有标准时，先说明覆盖项及回退项。将覆盖示例复制到项目，按实测图框、原生符号库、图层、安装板扩展区、项目四列嵌入式 `.f18` 和 PDF 方案填写。[制图标准覆盖](templates/project-standard-overrides.example.json)

## 能力和安全边界

公开查号发送型号和品牌信息。Data Portal 中国区认证下载依靠已登录的 EPLAN 2027，在该实例中运行初始化报告 `registerScript` 指向的本地脚本。库写入使用实际许可及审批后的目标，验证备份、精确变体、恢复与回读。[配置与注册操作](references/06-config-and-sync.md)

`runtime/prebuilt/eplan2027/` 只分发同仓公开源码构建的自研 DLL 和 EXE。EPLAN 官方程序集、第三方依赖、工程、部件库、登录信息和本机配置由使用者保存在本地。

审核特定客户或项目用语时，将词表放在仓库外，使用 UTF-8 文本，每行一个检测词。运行 `python scripts/privacy_audit.py --root . --blocklist-file ../private-terms.local.txt`。少量临时检测词可通过 `--extra-term` 添加。

项目以 MIT 许可发布。[许可文本](LICENSE)
