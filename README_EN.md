# EPLAN Engineering Skill

[![GitHub Actions CI](https://github.com/SuperWater925/eplan-engineering-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/SuperWater925/eplan-engineering-skill/actions/workflows/ci.yml) [![MIT License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

An agent skill for industrial electrical engineering in EPLAN. It includes configurable A4 drawing defaults, project intake, exact Data Portal part matching, a native API utility kit, and PDF delivery checks.

[中文说明](README.md)

## Workflow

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

## Get started in three steps

Clone the skill under your agent's skills directory, run setup in PowerShell, then use the intake, part matching, and native project commands. [SKILL.md](SKILL.md)

~~~powershell
git clone https://github.com/SuperWater925/eplan-engineering-skill.git eplan-engineering
Set-Location eplan-engineering
.\setup.ps1 -InstallPythonDeps
python scripts/generate_intake_template.py --output intake.xlsx
python scripts/inspect_intake.py --workbook intake.xlsx --output intake-report.json
.\runtime\local-bin\EplanApiLauncher.exe inspect project.elk inspect.json
~~~

Setup uses Python 3.10 or later and detects the local EPLAN installation. For EPLAN 2027, setup prefers the checksum-verified first-party binaries built from this repository. For EPLAN 2025 or 2026, it attempts a build of the API kit against the detected version. Local runtime files live under `runtime/local-bin/`. Use `.\setup.ps1 -DryRun` to review the plan and `.\setup.ps1 -Rebuild` to build from source. [Setup](setup.ps1) · [Build provenance](runtime/prebuilt/eplan2027/BUILD_PROVENANCE.md)

Excel commands require `openpyxl`. Use `--no-examples` to create a blank intake workbook. After entering verified formal records, add `--strict` to check the required sheets and their records. The inspector reads the workbook without saving or recalculating it.

The examples use paths relative to the skill checkout. You can also run the scripts by their absolute paths from any project directory. The environment and catalog commands look for project settings from that working directory. [Configuration and installed copies](references/06-config-and-sync.md)

## Run a script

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

`--check-refs` checks formal records for foreign keys, power loops and duplicate PLC addresses within each station. Reconcile native inspection and the R01 workbook by exact order number and main cable. The packager writes the UTF-8 manifest, excludes activity locks and verifies the ZIP. Static inspection checks relative paths, sizes, SHA256 and evidence under `logs/`. Exit code `0` means the requested checks passed. [Delivery workflow](references/04-native-workflow-and-qa.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md)

Use your real master path and page names. Resolve review items in the compiled specification, then apply verified placements and endpoints on a working copy. Use `--pages` or `--cabinet` for scoped generation, and `export-pdf --pages` for a review of changed pages. Generation backs up the project by default. Use `--no-backup` when a separate recovery baseline is ready. [Example specification](templates/project-spec.example.json) · [Shared part catalog](catalog/verified-parts.json) · [Native workflow](references/04-native-workflow-and-qa.md)

## Customize for your project

To reproduce the five-page EPLAN example, prepare the isolated A4 project, verify the required local article macros, and measure the drawing area of its frame. Run generation, native verification, and PDF verification in that order. [Example procedure](references/04-native-workflow-and-qa.md#五类标准页示范)

Copy the environment example to `.eplan-skill.local.json` in your project root. Set any installation, product variant, master-data directories, database, portal region, brand aliases, or corporate CA file needed by your project. A relative `projectRoot` resolves from the configuration file. Automatically discovered user and legacy skill settings use the working directory when `projectRoot` is unset. CLI arguments take precedence over environment variables and file settings. The default portal region is China (`cn`). Use `--region global` for the international catalog. [Environment example](config/eplan-skill.config.example.json)

Use `--config` or `EPLAN_SKILL_CONFIG` to select a particular file. Otherwise the tools check the nearest project settings, the user settings, and then the legacy skill-local file in that order. Reports include the selected `configSource`. Absolute script paths let you keep your working directory in the project while using one shared skill installation.

Before beginning, the assistant states that it will apply the built-in drawing rules when you have supplied no standard. When you supply project rules, the assistant lists the overrides and identifies any fields that still use defaults. Use the override example to record approved page bands, power group numbering, cable defaults, actual frame geometry, symbol libraries, layers, panel expansion space, panel forms, and the active PDF export scheme. Preserve the approved numbering system for localized revisions. [Drawing override example](templates/project-standard-overrides.example.json)

## Operating boundaries

Public matching sends model and brand queries to the selected Data Portal region. For authenticated downloads in the China region, run the script named by `registerScript` in the setup report from a signed-in EPLAN 2027 instance. Part-library changes, native editing, and restore verification require a licensed local EPLAN installation and an authorized working copy or verified backup. [Configuration and registration](references/06-config-and-sync.md)

The prebuilt files come entirely from the repository's public source and have a SHA256 manifest. Vendor assemblies, third-party dependencies, project files, part libraries, and credentials stay on the user's machine.

For project-specific privacy checks, keep a UTF-8 blocklist outside the repository with one literal term per line. Run `python scripts/privacy_audit.py --root . --blocklist-file ../private-terms.local.txt`. Use `--extra-term` for an additional term in a single run.

Distributed under the MIT license. [License](LICENSE)
