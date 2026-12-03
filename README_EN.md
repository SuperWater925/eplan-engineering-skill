# EPLAN Engineering Skill

[![GitHub Actions CI](https://github.com/SuperWater925/eplan-engineering-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/SuperWater925/eplan-engineering-skill/actions/workflows/ci.yml) [![MIT License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

An agent skill for industrial electrical engineering in EPLAN. It includes configurable A4 drawing defaults, project intake, exact Data Portal part matching, a native API utility kit, and PDF delivery checks.

[中文说明](README.md)

## Workflow

A legacy redraw starts with an approved source inventory and rebuilds every circuit as native EPLAN objects. A new design starts with verified R01 records. Use declarative generation for standard pages and an EplanSchematicDsl builder for complex circuits. Both paths pass the same release gate.

~~~mermaid
flowchart LR
    A["Project standard and reference sheets"] --> B["Verified R01 input records"]
    B --> C["Exact parts and 2D evidence"]
    C --> D["Representative circuits and native build"]
    D --> E["Independent native API readback"]
    D --> F["Rendered PDF and link checks"]
    E --> G["Design review or full release"]
    F --> G
~~~

| Area | Guide |
| --- | --- |
| A4 page organization, device tags, power distribution, PLC I/O, cable assemblies, and mounting panels | [Drawing rules JSON](rules/default-drawing-rules.json) · [Drawing standards](references/01-drawing-standards.md) |
| Fifteen-sheet workbook, formal records, cross-references, and validation | [R01 intake](references/02-excel-intake-schema.md) |
| Public search in the China and global regions, genuine 2D checks, and controlled library merges | [Data Portal workflow](references/03-dataportal-sync.md) |
| Native project build, release gates, PDF delivery, automated reports, and restore checks | [Native workflow and QA](references/04-native-workflow-and-qa.md) |
| Verified API behavior and placement pitfalls for Electric P8 workflows | [API playbook](references/05-eplan-api-playbook.md) |
| Optional live EPLAN MCP bridge and EPLAN 2027 read-only audit scripts | [EPLAN MCP bridge](references/07-eplan-mcp-bridge.md) · [MCP audit scripts](runtime/eplan-mcp-scripts/README.md) |

## Install on Windows

Clone a reviewed revision or unpack the release. Run the [cross-client installer](install-skill.ps1) from the skill source folder.

~~~powershell
.\install-skill.ps1 -Clients all -DryRun
.\install-skill.ps1 -Clients all -RunSetup
~~~

| Client | `-Clients` | Default skill directory |
| --- | --- | --- |
| GPT (Codex) | `codex` | <code>~/&#46;codex/skills/eplan-engineering</code> or under `CODEX_HOME` |
| Claude Code | `claude` | <code>~/&#46;claude/skills/eplan-engineering</code> or under `CLAUDE_CONFIG_DIR` |
| Gemini (Antigravity) | `gemini` | <code>~/&#46;gemini/config/skills/eplan-engineering</code> |

Use `-TargetDir` to choose the final skill directory and `-Force` to update an existing EPLAN skill copy. Open a new session in the client after installation. The installer reports its destination, local config path, and setup status. Upgrade backups go to `%LOCALAPPDATA%\eplan-engineering-skill\backups\` or the system temporary directory when `LOCALAPPDATA` is unset. Use `-BackupRoot` to select a location outside the client scan folders. Upgrades keep the newest two backups per client and remove legacy backup folders from the skills directory so the client finds a single `SKILL.md`. [Configuration and client discovery](references/06-config-and-sync.md)

`-RunSetup` uses Python 3.10 or later to detect EPLAN 2025, 2026, or 2027, create a local config, and prepare the native CLI and Python dependencies when a matching installation is available. The skill installs with the open R05 drawing defaults on computers without EPLAN. Select optional company assets with the [local config initializer](scripts/init_local_config.py).

~~~powershell
python scripts/init_local_config.py --auto --dry-run
python scripts/init_local_config.py --auto --template $companyMaster --frame $companyFrame --parts-database $companyParts --output "$PWD/engineering-config.local.json"
python scripts/preflight_env.py --config "$PWD/engineering-config.local.json"
~~~

Choose a `.zw1` or `.zw9` master, a `.fn1` frame, and an `.alk` parts database with its companion `.adb` directory. `--template-dir` can discover the master and frame in a given folder. Select the generated config with `--config` or `EPLAN_SKILL_CONFIG`.

Setup prefers the checksum-verified first-party binaries for EPLAN 2027. It builds for the detected EPLAN installation on 2025 and 2026. Use `setup.ps1 -DryRun` to review the runtime deployment or `setup.ps1 -Rebuild` to build from source. [Runtime setup](setup.ps1) · [Build provenance](runtime/prebuilt/eplan2027/BUILD_PROVENANCE.md)

Excel commands require `openpyxl`. Use `--no-examples` for a blank R01 workbook. Add `--strict` after entering verified formal records. The inspector reads the workbook without saving or recalculating it. You can call scripts by absolute path from any project directory, and the preflight and catalog tools discover project settings from that working directory.

## Cold start on a new computer

Run `install-skill.ps1 -Clients all -RunSetup` and use the matching local EPLAN installation and license. This workflow starts without an existing project, company master data, a parts database, or Data Portal macros.

1. Create an isolated project using `create-seed --from-eplan-base` or an available `.zw9` basic project template. Pass `--frame templates/frames/STANDARD_IEC_A4_LANDSCAPE.fn1 --apply-frame` and `--forms templates/forms/STANDARD_PANEL_4COL.f18`. Use `--author` and `--company` to fill in project metadata as needed.
2. Use `sync-articles` to populate `project.Articles` with matching public catalog records including dimensions, type designations, order numbers, and detailed `RT=6` `.ema` macros. `generate-pages` also fills gaps for matching catalog entries. Verify the type designation in column 4 of the embedded parts list on `/800`.
3. If the Data Portal switch macro is unavailable, generate an offline industrial 2D switch faceplate with `create-2d-macro --representation schematic --category switch`. Use the resulting `RT=1` schematic macro and copy the report's `switchPortAnchors` directly into the `AutoNetwork` page specification. Generate all planned pages and verify the native project and PDF. [Native workflow and QA](references/04-native-workflow-and-qa.md)

## Run a script

~~~powershell
python scripts/generate_intake_template.py --output intake.xlsx
python scripts/partscheck_match.py --model 6GK5008-0BA10-1AB2 --brand SIE --region global --check-2d
python scripts/partscheck_match.py --workbook intake.xlsx --output parts-plan.json --region cn --batch-partscheck --check-2d
python scripts/partscheck_match.py --model NDR-120-24 --brand MW --check-2d --concurrency 6 --cache-file ../part-metadata.local.json --cache-ttl-hours 24
python scripts/query_catalog.py --brand INO --category harness
python scripts/inspect_intake.py --workbook intake.xlsx --check-refs --strict
python scripts/compile_intake_to_spec.py --workbook intake.xlsx --output project-spec.json
.\runtime\local-bin\EplanApiLauncher.exe create-seed approved-master.zw1 working --keep-pages '=DEMO+c01/1'
.\runtime\local-bin\EplanApiLauncher.exe probe-geometry working/approved-master.elk geometry.json
.\runtime\local-bin\EplanApiLauncher.exe generate-pages working/approved-master.elk project-spec.json generation.json --pages '=DEMO+c01/20'
.\runtime\local-bin\EplanApiLauncher.exe verify-all working/approved-master.elk verification
python scripts/qa_pdf_visual.py verification/project.pdf --output verification/visual.json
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
python scripts/release_gate.py --project working/approved-master.elk --plan project-spec.json --launcher runtime/local-bin/EplanApiLauncher.exe --output-dir delivery --delivery-mode full-release --workbook intake.xlsx
python scripts/package_release.py --release-dir release --output-zip release.zip
python scripts/inspect_release.py --release-dir delivery/deliverables --archive delivery/release.zip --delivery-mode full-release
python scripts/privacy_audit.py --root .
~~~

`--check-refs` checks formal records for foreign keys, power loops and duplicate PLC addresses within each station. Reconcile native inspection and the R01 workbook by exact order number and main cable. The packager blocks activity locks, preserves EPLAN storage descriptors and checks the ZIP against the UTF-8 manifest. Static inspection checks relative paths, byte counts, SHA256 and recorded QA. [Delivery workflow](references/04-native-workflow-and-qa.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

Use the actual master, frame, and full page names from the project. Resolve review items in the compiled specification, then use `--pages` to generate one representative circuit on its own working copy. Run `verify-all` and the PDF check before generating more pages. Generation backs up the project by default. Use `--no-backup` when a separate recovery baseline is ready. [Automatic 24 V example](templates/project-spec.example-auto-power.json) · [Five explicit page specifications](templates/project-spec.example.json) · [Native workflow](references/04-native-workflow-and-qa.md)

## Delivery modes

`design-review` checks the reviewed page plan, native `/800` panel layouts with embedded four-column legends where required, and an interactive PDF. `full-release` adds native reports, verified `.zw1` restore, verified `.zw9` rebuild, BOM reconciliation and static package inspection. Run `release_gate.py` for either mode. Import the company plot frame and approved report forms with `create-seed --frame` and `--forms`. [Delivery requirements](references/04-native-workflow-and-qa.md#设计审图与生产发布)

## Drafting with text-only models

For a text-only model such as a standard DeepSeek model, begin with the 24 V single-supply example and compile in `--layout-mode auto`. The native generator accepts reviewed declarative specs for twelve page families, including AC, drives, field wiring, safety, cabinet doors and equipment overviews. Use the native findings and PDF `repairHints` to correct geometry and connectivity. Vision-capable Claude, GPT, and Gemini models can also check spacing and legibility against the rendered pages. Pass the representative-page gates before expanding the batch. [Automatic layout inputs and checks](references/04-native-workflow-and-qa.md#原生几何与声明式自动布局)

## Customize for your project

To reproduce the five-page EPLAN example, prepare the isolated A4 project, verify the required local article macros, and measure the drawing area of its frame. Run generation, native verification, and PDF verification in that order. [Example procedure](references/04-native-workflow-and-qa.md#五类标准页示范)

Copy the environment example to `.eplan-skill.local.json` in your project root. Set any installation, product variant, master-data directories, database, portal region, brand aliases, or corporate CA file needed by your project. A relative `projectRoot` resolves from the configuration file. Automatically discovered user and legacy skill settings use the working directory when `projectRoot` is unset. CLI arguments take precedence over environment variables and file settings. The default portal region is China (`cn`). Use `--region global` for the international catalog. [Environment example](config/eplan-skill.config.example.json)

Use `--config` or `EPLAN_SKILL_CONFIG` to select a particular file. Otherwise the tools check the nearest project settings, the user settings, and then the legacy skill-local file in that order. Reports include the selected `configSource`. Absolute script paths let you keep your working directory in the project while using one shared skill installation.

Before beginning, the assistant states that it will apply the built-in drawing rules when you have supplied no standard. When you supply project rules, the assistant lists the overrides and identifies any fields that still use defaults. Use the override example to record approved page bands, power group numbering, cable defaults, actual frame geometry, symbol libraries, layers, panel expansion space, panel forms, and the active PDF export scheme. Preserve the approved numbering system for localized revisions. [Drawing override example](templates/project-standard-overrides.example.json)

## Operating boundaries

Public matching sends model and brand queries to the selected Data Portal region. For authenticated downloads in the China region, run the script named by `registerScript` in the setup report from a signed-in EPLAN 2027 instance. Part-library changes, native editing, and restore verification require a licensed local EPLAN installation and an authorized working copy or verified backup. [Configuration and registration](references/06-config-and-sync.md)

The prebuilt files come entirely from the repository's public source and have a SHA256 manifest. Vendor assemblies, third-party dependencies, project files, part libraries, and credentials stay on the user's machine.

For project-specific privacy checks, keep a UTF-8 blocklist outside the repository with one literal term per line. Run `python scripts/privacy_audit.py --root . --blocklist-file ../private-terms.local.txt`. Use `--extra-term` for an additional term in a single run.

## Contributing back via PR

If you encounter a schematic topology, page generator, 2D macro style, catalog part, gate rule, or EPLAN API capability that this skill does not yet support, build and verify it locally first, then open a sanitized Pull Request to `https://github.com/SuperWater925/eplan-engineering-skill` after passing `unittest` and `privacy_audit.py`. [Contributing](CONTRIBUTING.md)

Distributed under the MIT license. [License](LICENSE)
