# 项目配置和技能同步

在项目目录使用已安装脚本的完整路径。用正在使用的 EPLAN 产品及版本做静态预检，再进入需有授权的原生宿主操作。

~~~powershell
python "$skillRoot/scripts/preflight_env.py" --eplan-version auto
python "$skillRoot/scripts/inspect_intake.py" --workbook engineering-intake.xlsx --strict
~~~

## 每次使用时检查更新

从当前客户端实际加载的技能目录运行 [check_skill_update.py](../scripts/check_skill_update.py)。检查器只读查询官方 GitHub 仓库默认分支，并与本地 Git 提交或安装时记录的 `config/skill-source.json` 比较。两次发布之间的提交也会被发现。

- `update_available` 时，依据 `commits` 和 `compare_url` 用中文概述从本地提交到目标提交的变化，给出两个短提交号。若标题含糊或返回的标题少于 `ahead_by`，查看这两个提交之间的 `CHANGELOG.md` 或文件差异后再概述。请用户选择「现在更新」或「继续使用当前版」。等待答复期间保留当前安装。
- 选择「现在更新」后，只更新当前使用的技能到刚说明的确切提交。Git 工作副本先检查本地改动，再快进到目标。安装副本从该提交的独立源码目录按下节部署到当前客户端。先在暂存副本合并需要保留的本地定制（包括本检查流程），遇到内容冲突时列明文件，请用户决定。完成后回读提交、确认入口可用，再继续原任务。选择「继续使用当前版」则立即用当前版本继续，下次调用重新检查。
- `up_to_date` 时直接继续。`local_ahead` 或 `diverged` 时简述版本关系，保留当前版本继续。`baseline_unknown` 或 `unavailable` 时说明本次无法确认以及原因，继续原任务，下次调用重新检查。

## 三端安装与本机配置

将同一份经过审核的发布文件解压或克隆到新电脑，在技能源目录的 PowerShell 里运行 [install-skill.ps1](../install-skill.ps1)。`-RunSetup` 需要 Python 3.10+，用于生成本机配置、探测 EPLAN 2025/2026/2027 并在匹配时准备 CLI 和 Python 依赖。静态探测使用本机注册表及安装目录。未找到匹配的 Platform 和产品时，仍安装技能并保留可用的默认 R05 配置，摘要中的 `setupStatus` 为 `skipped-no-matching-eplan`。

| 客户端 | `-Clients` | 默认技能目录 |
| --- | --- | --- |
| GPT (Codex) | `codex` | <code>~/&#46;codex/skills/eplan-engineering</code>，也读取 `CODEX_HOME` |
| Claude Code | `claude` | <code>~/&#46;claude/skills/eplan-engineering</code>，也读取 `CLAUDE_CONFIG_DIR` |
| Gemini (Antigravity) | `gemini` | <code>~/&#46;gemini/config/skills/eplan-engineering</code> |

客户端使用其他目录时，用 `-TargetDir` 指定最终技能目录。Gemini CLI 的用户级目录通常为 <code>~/&#46;gemini/skills/eplan-engineering</code>。安装完成后在客户端新开会话，确认发现 `eplan-engineering`。[Codex](https://developers.openai.com/blog/eval-skills) · [Claude Code](https://docs.anthropic.com/en/docs/claude-code/skills) · [Antigravity](https://antigravity.google/docs/ide/skills) · [Gemini CLI](https://geminicli.com/docs/cli/skills/)

~~~powershell
.\install-skill.ps1 -Clients all -DryRun
.\install-skill.ps1 -Clients codex,claude,gemini -RunSetup
.\install-skill.ps1 -Clients gemini -TargetDir $customSkillDir -DryRun
~~~

如果 Windows PowerShell 限制加载脚本，可从审核过的发布目录使用仅对本次进程生效的方式运行。

~~~powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\install-skill.ps1 -Clients all -RunSetup
~~~

`-DryRun` 只打印目标路径、动作和配置位置。默认跳过已经存在的目标。更新时使用 `-Force`，安装器用干净文件替换技能，并保留旧安装备份与已有的本机配置。默认备份根为 `%LOCALAPPDATA%\eplan-engineering-skill\backups\`。`LOCALAPPDATA` 为空时，改用系统临时目录中的 `eplan-engineering-skill/backups`。`-BackupRoot` 可指定客户端扫描范围外的备份根。如果备份根和系统临时目录都与安装目标不同卷，使用 `-BackupRoot` 选择与安装目标同卷且位于技能扫描范围外的目录，以便原子切换。旧安装保存为 `<client>-<timestamp>-<guid>/previous`，每客户端保留最新两份。升级同时清理目标 `skills/` 根下旧格式的 `eplan-engineering-install-*` 目录，避免客户端再次发现其中的 `SKILL.md`。JSON 摘要报告 `backupRoot` 及每个目标的 `backupPath`、`cleanedLegacyBackups`、`configPath` 和部署状态。对全部客户端使用同一个 `-TargetDir` 时只复制一次。

### 可选企业母版、图框与部件库

优先使用本机已配置的企业 `.fn1` 和 `.zw9`。没有企业母版时，使用[随仓 IEC A4 横向图框](../templates/frames/STANDARD_IEC_A4_LANDSCAPE.fn1)。将文件路径直接传给 `create-seed --frame`，再加 `--apply-frame`。EPLAN 把图框嵌入隔离工程，并保留原生 0–9 / A–F 坐标与动态页标题。

[本机配置工具](../scripts/init_local_config.py)默认在技能目录的 `config/eplan-skill.config.json` 写入私有配置，该文件已纳入 Git 忽略规则。新电脑可直接使用 `--auto`，混装时以 `--eplan-version 2025`、`2026`、`2027` 或小版本前缀限制范围。`--dry-run` 只输出配置预览和探测提示。`--output` 可另选输出，已存在的配置请手动调整或生成到新位置后核对。

~~~powershell
python scripts/init_local_config.py --auto --dry-run
python scripts/init_local_config.py --auto --eplan-version 2026 --template-dir $companyAssets --template $companyMaster --frame $companyFrame --parts-database $companyParts --output "$PWD/.eplan-skill.local.json"
python scripts/preflight_env.py --config "$PWD/.eplan-skill.local.json"
~~~

`--template-dir` 只检查指定目录的直接文件。遇到多个 `.zw1` 或 `.zw9` 企业母版或多个 `.fn1` 图框时，使用 `--template` 和 `--frame` 指定，配置预览会提示歧义。部件库使用 `.alk` 与同名 `.adb` 目录。缺企业资产时用开源 R05 规则，企业母版、图框和部件库留空。EPLAN 的机器路径由实际安装探测。

已生成的默认配置可以用 `--config "$skillRoot/config/eplan-skill.config.json"` 或会话变量 `EPLAN_SKILL_CONFIG` 选用。项目配置发现顺序见后文。`drawingRules` 是相对技能根的默认规则入口，`projectTemplate` 和 `frame` 保存待用于工程的资产路径。建工程时经审核将其传给对应的原生建种子或模板创建流程，例如 `create-seed --frame` 导入图框。`partsDatabase` 可供预检和库工具读取。[原生建种子与验收](04-native-workflow-and-qa.md)

## 新电脑零依赖冷启动

安装并准备匹配的 EPLAN 原生 CLI 后，可用随技能分发的资产出图。流程只需要常规的 EPLAN 安装、许可证和环境初始化。

1. 没有旧工程时，在空输出目录用 `create-seed --from-eplan-base` 创建隔离工程，或提供可用的 `.zw9` 基础模板。传 `--frame templates/frames/STANDARD_IEC_A4_LANDSCAPE.fn1 --apply-frame` 与 `--forms templates/forms/STANDARD_PANEL_4COL.f18`，按需加 `--author`、`--company`。从技能根运行命令或传入这些资产的绝对路径。
2. 先运行 `scripts/resolve_parts.py` 闭合 `resolved-parts.json`（只读查本机 `.alk`/`.adb` + 官方 Data Portal）；**仅在 `resolve_parts.py` 返回 `needs_user_decision` 且获用户明确授权后执行**程序化详细 `RT=6` 宏生成。本机部件库为空时，向种子 `.elk` 运行 `sync-articles`，用公版记录及已解析的干净宏在工程 `project.Articles` 中补齐匹配器件的毫米尺寸、类型号、订货号及 `RT=6` `.ema`。回读 `/800` 四列嵌入式清单，核实第 4 列“类型号”。
3. 缺 Data Portal 交换机宏时，**仅在 `resolve_parts.py` 返回 `needs_user_decision` 且获用户明确授权后执行** `create-2d-macro --representation schematic --category switch` 按已核实的规格离线生成 `RT=1` 原理图工业 2D 交换机面板宏。将报告中的 `switchPortAnchors` 用于 `AutoNetwork` 网络页（或蓝图 `fallbackMacroPath` / `fallbackAnchorsJsonPath`），然后按审定规格执行 `build-project-dsl` / `generate-pages`。完成代表页、全部规划页及发布验收。[工作副本与原生验收](04-native-workflow-and-qa.md)

## 初始化本机运行环境

从技能根运行 [setup.ps1](../setup.ps1) 或 [Python 初始化入口](../scripts/bootstrap_runtime.py)。

~~~powershell
.\setup.ps1 -DryRun
.\setup.ps1 -InstallPythonDeps
python scripts/bootstrap_runtime.py --rebuild
~~~

需要 Python 3.10+。`-InstallPythonDeps` 安装缺少的 `openpyxl`、PyMuPDF。`-DryRun` 输出 JSON 计划并核查安装、依赖和准备条件。如需 `-WriteConfig`，先进入实际工程目录，再用初始化脚本的完整路径调用。使用 `-EplanVersion`、`-PlatformBin`、`-VariantBin` 或 `-Config` 指定自定义安装；Python 入口接受相应的连字符参数。

也可用 `python -m pip install -r requirements.txt` 安装离线依赖。初始化 JSON 列出 `build-reports`、`render-dxf`、`create-2d-macro` 等当前命令。对账、R01 深查、宏静态质检、打包及其自检可在 Windows 或 Linux 运行，原生工程命令仍需要本机 EPLAN。[依赖清单](../requirements.txt) · [CI 配置](../.github/workflows/ci.yml)

初始化使用本机 EPLAN 的 Platform 与 Electric P8 程序目录。2027 优先读取配套的 [SHA256 清单](../runtime/prebuilt/eplan2027/checksums.sha256)，校验后部署同仓源码构建的自研程序。2025/2026 和显式重建使用本机 .NET Framework 编译器构建通用 API 工具，重建 2027 下载插件另用 .NET SDK。EPLAN 启动程序集只从用户已安装的版本部署到 Git 忽略的 `runtime/local-bin/`。[构建来源](../runtime/prebuilt/eplan2027/BUILD_PROVENANCE.md)

### 原生工程 CLI 与 PDF 门禁

~~~powershell
.\runtime\local-bin\EplanApiLauncher.exe inspect project.elk inspect.json
.\runtime\local-bin\EplanApiLauncher.exe audit project.elk native-audit.json
.\runtime\local-bin\EplanApiLauncher.exe probe-panel project.elk panel.json
.\runtime\local-bin\EplanApiLauncher.exe export-pdf project.elk export.pdf
python scripts/qa_pdf_visual.py export.pdf --output visual.json --overrides project-standard-overrides.json
~~~

启动器前置选项 `--platform-bin`、`--variant-bin`、`--version` 可指定当前工程对应版本，也识别 `EPLAN_PLATFORM_BIN`、`EPLAN_VARIANT_BIN` 和 `EPLAN_VERSION`。自定义工具可通过前置 `--worker` 和 `--worker-type` 加载。其公共静态入口为 `int Run(string platformBin, string variantBin, string[] arguments)`。自带命令以已安装版本和许可为基础。审计报告 exit 2 表示发现需要处理的项目项，exit 1 表示运行失败。

[PDF 视觉门禁](../scripts/qa_pdf_visual.py) 从[默认制图规则](../rules/default-drawing-rules.json)读取阈值，可用 `--overrides` 覆盖 `drawingFrame.innerBoxMm` 和 `qa.visual` 等字段。内框位置从纸张左上角按毫米测量并填实测 `x`、`y`、`width`、`height`。标题栏在内框内时可填写 `contentInsetsMm` 的实际退距。缺少内框配置时，脚本尝试从 PDF 矢量图框判断，必要时用纸幅作计算参考并在报告标出。

用 `--dense-pages 4,7-9` 指定密集回路页，用 `--schematic-pages 2-10` 限定核查页范围，页号使用从 1 开始的 PDF 页序。需要显式指定安装板页时用 `--panel-pages`，需要留渲染图时用 `--render-dir`。报告包含裁切、重叠、安装板线宽、边距和中心偏差、草稿措辞及内部 `GoTo` 跳转。默认 `jumpMode` 为 `widget`，项目允许普通内部链接时可改用 `widget-or-link`。独立印刷样张可用 `--no-jump-check`，交互版按项目范围验收跳转。

### EPLAN 2027 Data Portal 注册

在授权的 EPLAN 2027 中国区登录实例中，使用 EPLAN 的脚本运行命令执行初始化 JSON 中 `registerScript` 指向的本地脚本，默认位于 `runtime/local-bin/RegisterDataPortalBridge.cs`。该版本已绑定本地部署目录。直接运行仓库中的[注册脚本源码](../runtime/dataportal-bridge/download/RegisterDataPortalBridge.cs)时，在启动 EPLAN 前把进程环境变量 `EPLAN_ENGINEERING_RUNTIME_BIN` 设为本地部署目录的绝对路径。

~~~powershell
python runtime/dataportal-bridge/pipeline/run_excel_to_library.py --status
python runtime/dataportal-bridge/pipeline/run_excel_to_library.py --workbook intake.xlsx --database approved-library.alk
~~~

默认预检工作簿、匹配并下载部件、生成库合并计划。确认目标、下载回执、精确变体、备份及恢复路径后，在实际授权写入时传 `--apply`。管线的受管目录默认位于目标库旁，按项目配置可用 `--managed-dir` 覆盖。

## 配置发现与覆盖

项目目录可以同时保存 `project-standard-overrides.json` 和 `project-parts.local.json`。前者定义规则差异和经过审批的生成页设置，后者按品牌加精确订货号补充实测尺寸、本机部件号与宏路径。PDF 并发使用 `--workers`，门户 2D 查询使用 `--concurrency`、`--cache-file` 与 `--cache-ttl-hours`。安装板的 `--macro-cache`、门户缓存和生成规格保存在各项目私有工作区。部署继续用 `setup.ps1` 构建全部 API 源码或校验预编译包。[工程规格示例](../templates/project-spec.example.json) · [目录查询](../scripts/query_catalog.py)

从 [环境配置示例](../config/eplan-skill.config.example.json) 开始。需要跨项目复用的安装位置可放在用户配置，部件库和选型约定宜留在各项目。预检和门户查号一次选择一份 JSON，按以下顺序找文件。

1. `--config` 指定的文件。
2. `EPLAN_SKILL_CONFIG` 指定的文件。
3. 从当前目录向上找到的最近一个 `.eplan-skill.local.json`。
4. 用户目录中的 `eplan-skill/config.local.json`。Windows 以 `%APPDATA%` 为基准，其他系统以 `XDG_CONFIG_HOME` 或家目录的 `.config` 为基准。
5. 安装技能目录中的 `config/eplan-skill.config.json`。
6. 技能目录原有的 `config/eplan-skill.config.local.json`。

工具报告 `configSource` 和 `configSourceKind`。字段优先级为 CLI 参数、相应环境变量、所选配置中的值、工具默认值。`EPLAN_PLATFORM_BIN`、`EPLAN_VARIANT_BIN`、`EPLAN_DATA_ROOT`、`EPLAN_PARTS_DB` 和 `EPLAN_PORTAL_REGION` 可分别覆盖机器或项目配置。命令行和环境变量中的相对路径以当前工作目录为基准。路径支持用户主目录和环境变量展开。

配置内的相对 `projectRoot` 以配置文件所在目录为基准。`projectRoot` 缺省或为 `null` 时，自动找到的用户配置（`user`）、安装技能配置（`installed`）和旧版技能配置（`legacy`）使用当前工作目录。项目配置（`project`）、`--config`（`cli`）和 `EPLAN_SKILL_CONFIG`（`environment`）选择的配置继续使用配置文件所在目录。其余配置中的相对路径通常以此项目根为基准。

`--eplan-version` 接受 `auto`、年份或小版本前缀。自定义安装可直接设置 `eplanPlatformBin`、`eplanVariantBin` 与 `eplanDataRoot`。`masterDataDirs` 中的相对目录以已选择的主数据根为基准，未发现该根时使用项目根。`companySubdir` 是分类目录下的可选企业子目录。门户默认使用 `cn`。用 `brandAliases` 补项目品牌别名，必要时用 `caBundle` 或 `--ca-bundle` 增加载入的企业 CA。HTTPS 校验保持启用。

环境探测和历史受管状态检查是只读的。`staleMachinePathSuspected` 表示发现可能的旧机路径。迁移前先保存库、资源、状态和备份，独立验证迁移后的路径、精确变体及资源哈希，再按授权更新管理状态。不要根据同名文件直接确认迁移。

## 安装、备份与更新

1. 为每个代理确认实际使用的技能根目录。将经过评审的源仓克隆或复制到该目录下的 `eplan-engineering` 子目录。子目录根应有 `SKILL.md`、`setup.ps1`、`scripts`、`references`、`rules`、`runtime`、`config` 和 `templates`。
2. 用 `install-skill.ps1 -Force` 更新已安装的副本，按摘要中的 `backupPath` 和 `cleanedLegacyBackups` 核对切换。对从 Git 克隆且工作树干净的副本，可以用 `git pull --ff-only` 更新。
3. 比较已安装 `SKILL.md` 与目标版本，核对被引用的文件齐全。旧的四个拆分版 EPLAN 技能若仍被 Claude 或其他代理发现，在核对备份与新版可用后按平台方式停用旧项，以避免同时匹配两套规则。

在已有技能根目录中全新安装时，可从指定的同一版本分别克隆到各代理目录。下面两项为调用方选定的仓库或克隆来源和技能根目录。

~~~powershell
git clone $reviewedSource (Join-Path $skillsRoot 'eplan-engineering')
~~~

仓库发布前使用 [脱敏审计](../scripts/privacy_audit.py) 的默认全量模式，确保发布文件不包含本机配置或项目资料。在本机工程机上如需略过 Git 忽略的未跟踪文件，可显式添加 `--respect-gitignore`。运行离线测试使用 `python -B -m unittest discover -s tests`。

GitHub Actions 在 Windows 和 Linux 上验证单测、仓库隐私、九个预编译条目和离线交付链。项目交付 ZIP 放在项目工作区，源仓库只登记经过校验的自研预编译产物。[预编译来源](../runtime/prebuilt/eplan2027/BUILD_PROVENANCE.md) · [安全说明](../SECURITY.md)
