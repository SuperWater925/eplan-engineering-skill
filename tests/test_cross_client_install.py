"""Offline requirements for the Windows installer and private configuration initializer."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from scripts import init_local_config, preflight_env


ROOT = Path(__file__).resolve().parents[1]
SKILL_NAME = "eplan-engineering"
CONFIG = Path("config/eplan-skill.config.json")
MINDSET_GUIDE = "references/00-engineering-mindset.md"
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")


class SkillContractTests(unittest.TestCase):
    def test_protected_sections_match_baseline_verbatim(self):
        contents = (ROOT / "SKILL.md").read_bytes()
        sections = {section.splitlines()[0].decode("utf-8"): b"## " + section
                    for section in contents.split(b"\n## ")[1:]}
        # c13c482 contains the protocol and original routing table in one section.
        hashes = {
            "默认制图规则告知协议": "1f8e3764fa00ba1675acedcff42cda206e6e827684340b21392f11498e5432a9",
            "GitHub Star": "3f46a17ec49314468e0d4b4dabda7b257f9595127e0c2aeb07ec89fea45a623d",
        }
        for heading, expected in hashes.items():
            with self.subTest(heading=heading):
                self.assertEqual(sha256(sections[heading]).hexdigest(), expected)

        self.assertEqual(list(sections)[:3], ["默认制图规则告知协议", "工程师出图心智与完整回路原则", "任务入口"])
        rows = [line for line in sections["任务入口"].splitlines(keepends=True) if line.startswith(b"|")]
        self.assertGreaterEqual(len(rows), 9)
        first_link = rows[2].decode("utf-8").split("|")[2].strip()
        self.assertEqual(first_link, f"[工程师出图心智与完整回路]({MINDSET_GUIDE})")
        self.assertTrue((ROOT / MINDSET_GUIDE).is_file())
        original_table = b"".join(rows[:2] + rows[3:7])
        self.assertEqual(sha256(original_table).hexdigest(),
                         "77a0c35a87d6a290166d32f4e8a6562db91739d33a856f1c13dda1e67c8f143d")
        extra_links = {row.decode("utf-8").split("|")[2].strip() for row in rows[7:]}
        self.assertIn("[符号速查与默认初选库](references/08-symbol-cheatsheet-and-starter-bom.md)", extra_links)
        self.assertIn("[高层电路积木与排版助手](references/07-dsl-circuit-blocks.md)", extra_links)
        self.assertTrue((ROOT / "references/07-dsl-circuit-blocks.md").is_file())
        self.assertTrue((ROOT / "references/08-symbol-cheatsheet-and-starter-bom.md").is_file())

    def test_cross_model_redraw_and_release_requirements(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        for phrase in (
            "模式 A｜已有旧图重绘 / 升级迁移", "模式 B｜全新工程设计",
            "source-manifest.json", "100%", "待核", "EplanSchematicDsl", "run-builder", "release_gate.py",
            "/10–/799", "PageType=Graphics", "render-dxf", "3 元件", "零连线悬空端子", "/800",
            "2–3 个", "代表页通过后", "Error 归零", "安装板器件覆盖率", "高清 PNG", "高密几何门禁",
            "GPT / Codex", "Gemini / Antigravity", "Claude Code", "scripts/check_source_coverage.py",
            "templates/project-spec.r05-reference.json", "examples/r05-builder-example.cs",
            "examples/r05-reference/README.md", "scripts/init_local_config.py", "install-skill.ps1",
            "遇到不支持能力时回馈共建（提交 PR）", "https://github.com/SuperWater925/eplan-engineering-skill",
            "CONTRIBUTING.md",
            "选项 1｜先核对 R01 再出图", "选项 2｜先出设计审图版图纸再核对",
            "--from-eplan-base", "STANDARD_IEC_A4_LANDSCAPE.fn1", "STANDARD_PANEL_4COL.f18",
            "sync-articles", "project.Articles", "--representation schematic", "switchPortAnchors",
            "AddMotor3Phase", "AddSolenoidValve", "AddCoil", "AddContactNO", "AddContactNC",
            "AddPushButton", "AddEmergencyStop", "AddPilotLamp", "AddSensor3Wire", "AddDeviceBox",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_anti_degradation_configuration(self):
        rules = json.loads((ROOT / "rules/default-drawing-rules.json").read_text(encoding="utf-8"))
        gates = rules["antiDegradationGates"]
        self.assertEqual(gates["circuitPageBand"], [10, 799])
        self.assertEqual(gates["minPanelDeviceCoverageRatio"], 0.9)
        self.assertEqual(gates["detailedFallback2dMacroStyle"], "detailed")
        for key in ("disallowGraphicsInCircuitRange", "requireNativeErrorZero",
                    "disallowZeroConnectionTerminals", "legacyRedrawRequiresSourceManifest"):
            self.assertIs(gates[key], True)

    def test_release_receipt_and_native_drawing_contract_in_both_documents(self):
        for path in (ROOT / "SKILL.md", ROOT / "references/04-native-workflow-and-qa.md"):
            with self.subTest(document=path.name):
                text = path.read_text(encoding="utf-8")
                for phrase in ("PANP", "ReportBlock", "G.Rectangle", "G.Line", "G.Text", "截断",
                               "Blackbox", "IEC", "硬性交付回执契约", "release_gate.py", "release-gate.json",
                               "退出码", "设计页数与连接数", "覆盖率", "Error", "高清 PNG"):
                    self.assertIn(phrase, text)


class ConfigInitializerTests(unittest.TestCase):
    def test_dry_run_creates_no_directory(self):
        with TemporaryDirectory() as temporary:
            target = Path(temporary) / "uncreated" / "settings.json"
            result = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/init_local_config.py"),
                 "--auto", "--dry-run", "--output", str(target), "--eplan-version", "2026.9999.9876"],
                capture_output=True, encoding="utf-8", check=True, timeout=30,
            )
            receipt = json.loads(result.stdout)
            self.assertTrue(receipt["dryRun"])
            self.assertFalse(receipt["written"])
            self.assertFalse(target.parent.exists())
            self.assertEqual(receipt["config"]["drawingRules"], "rules/default-drawing-rules.json")

    def init_config(self, *args):
        with redirect_stdout(StringIO()) as stdout:
            self.assertEqual(init_local_config.main(list(map(str, args))), 0)
            return json.loads(stdout.getvalue())

    def test_auto_writes_default_without_any_eplan_or_enterprise_assets(self):
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / CONFIG
            with patch.object(preflight_env, "registry_paths", return_value=preflight_env.RegistryPaths()), \
                    patch.object(preflight_env, "installation_roots", return_value=[]):
                receipt = self.init_config("--auto", "--output", output)
            config = json.loads(output.read_text(encoding="utf-8"))
            self.assertTrue(receipt["written"])
            self.assertEqual(config, receipt["config"])
            self.assertEqual(config["eplanVersion"], "auto")
            self.assertTrue((ROOT / config["drawingRules"]).is_file())
            for key in ("eplanPlatformBin", "eplanVariantBin", "projectTemplate", "frame", "partsDatabase"):
                self.assertIsNone(config[key])
            failed = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts/init_local_config.py"),
                 "--output", str(output), "--eplan-version", "2026.9999.9876"],
                capture_output=True, encoding="utf-8", timeout=30,
            )
            self.assertEqual(failed.returncode, 2)
            self.assertEqual(json.loads(output.read_text(encoding="utf-8")), config)

    def test_auto_selects_matching_installation_and_optional_company_assets(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            installations = root / "installations"
            for version in ("2026.0.4", "2027.0.3", "2028.0.0"):
                platform = installations / "Platform" / version / "Bin"
                variant = installations / "Electric P8" / version / "Bin"
                platform.mkdir(parents=True)
                variant.mkdir(parents=True)
                for name in preflight_env.PLATFORM_FILES:
                    (platform / name).write_bytes(b"offline test")
                (variant / "W3u.exe").write_bytes(b"offline test")
            company = root / "company assets"
            company.mkdir()
            for name in ("equipment.fn1", "master.zw9", "parts.alk"):
                (company / name).write_bytes(b"offline test")
            (company / "parts.adb").mkdir()
            output = root / CONFIG
            with patch.object(preflight_env, "registry_paths", return_value=preflight_env.RegistryPaths()), \
                    patch.object(preflight_env, "installation_roots", return_value=[installations]), \
                    patch.object(preflight_env, "data_root_candidates", return_value=[]):
                newest = self.init_config("--auto", "--dry-run", "--output", output)
                self.assertEqual(newest["config"]["eplanVersion"], "2027.0.3")
                self.init_config("--auto", "--eplan-version", "2026", "--output", output,
                                 "--template-dir", company, "--parts-database", company / "parts.alk")
            config = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(config["eplanVersion"], "2026.0.4")
            self.assertEqual(Path(config["eplanPlatformBin"]), installations / "Platform/2026.0.4/Bin")
            self.assertEqual(Path(config["eplanVariantBin"]), installations / "Electric P8/2026.0.4/Bin")
            self.assertEqual(Path(config["frame"]), company / "equipment.fn1")
            self.assertEqual(Path(config["projectTemplate"]), company / "master.zw9")
            self.assertEqual(Path(config["partsDatabase"]), company / "parts.alk")


@unittest.skipUnless(POWERSHELL, "PowerShell is required to exercise the installer")
class InstallerTests(unittest.TestCase):
    def run_installer(self, *args, script=ROOT / "install-skill.ps1", env=None):
        command = [POWERSHELL, "-NoProfile", "-NonInteractive"]
        if os.name == "nt":
            command += ["-ExecutionPolicy", "Bypass"]
        result = subprocess.run([*command, "-File", str(script), *map(str, args)], env=env,
                                capture_output=True, encoding="utf-8", errors="replace", timeout=45)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    @unittest.skipUnless(shutil.which("git"), "Git is required to build installer source fixtures")
    def test_upstream_revision_from_checkout_and_archive_only(self):
        repository = "SuperWater925/eplan-engineering-skill"
        provenance = Path("config/skill-source.json")
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            checkout = root / "checkout"
            (checkout / "config").mkdir(parents=True)
            for name in ("install-skill.ps1", ".gitattributes"):
                shutil.copyfile(ROOT / name, checkout / name)
            (checkout / provenance).write_text(json.dumps({"repository": repository, "commit": "$Format:%H$"}),
                                               encoding="utf-8")
            (checkout / "SKILL.md").write_text("name: eplan-engineering\n", encoding="utf-8")
            (checkout / "config/eplan-skill.config.example.json").write_text("{}", encoding="utf-8")

            def git(*args):
                return subprocess.check_output(["git", "-C", str(checkout), *args], encoding="utf-8").strip()

            git("init", "--quiet")
            git("remote", "add", "origin", f"https://github.com/{repository}.git")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", "-c",
                "commit.gpgsign=false", "-c", "core.hooksPath=disabled-hooks", "commit", "-qm", "fixture")
            expected = {"repository": repository, "commit": git("rev-parse", "HEAD")}
            target = root / "skills" / SKILL_NAME
            options = ("-Clients", "codex", "-TargetDir", target, "-BackupRoot", root / "backups", "-Force")

            def install(source):
                self.run_installer(*options, script=source / "install-skill.ps1")

            install(checkout)
            self.assertEqual(json.loads((target / provenance).read_text(encoding="utf-8")), expected)

            archive = root / "export.zip"
            git("archive", "--format=zip", "-o", str(archive), "HEAD")
            extracted = checkout / "source-without-git"
            with zipfile.ZipFile(archive) as package:
                package.extractall(extracted)
            install(extracted)
            self.assertEqual(json.loads((target / provenance).read_text(encoding="utf-8")), expected)

            (extracted / provenance).unlink()
            install(extracted)
            self.assertFalse((target / provenance).exists(), "Unversioned sources must not inherit parent or prior SHA")

            git("remote", "set-url", "origin", "https://github.com/example/fork.git")
            (checkout / provenance).write_text(json.dumps(expected), encoding="utf-8")
            install(checkout)
            self.assertFalse((target / provenance).exists(), "A foreign checkout overrides any stale source receipt")

    def test_dry_run_resolves_clients_and_custom_destination(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            env = {**os.environ, "CODEX_HOME": str(root / "codex"), "CLAUDE_CONFIG_DIR": str(root / "claude")}
            receipt = self.run_installer("-Clients", "all", "-DryRun", "-RunSetup", env=env)
            rows = {row["clients"][0]: row for row in receipt["installations"]}
            self.assertEqual(set(rows), {"codex", "claude", "gemini"})
            self.assertTrue(receipt["dryRun"])
            self.assertTrue(receipt["runSetup"])
            for client in ("codex", "claude"):
                self.assertEqual(Path(rows[client]["target"]), root / client / "skills" / SKILL_NAME)
                self.assertFalse((root / client).exists())
            self.assertEqual(Path(rows["gemini"]["target"]).parts[-4:],
                             ("." + "gemini", "config", "skills", SKILL_NAME))
            custom = root / "custom skills" / SKILL_NAME
            receipt = self.run_installer("-Clients", "codex,claude", "-TargetDir", custom, "-DryRun")
            row, = receipt["installations"]
            self.assertEqual(row["clients"], ["codex", "claude"])
            self.assertEqual(Path(row["target"]), custom)
            self.assertEqual(Path(row["configPath"]), custom / CONFIG)
            self.assertFalse(custom.parent.exists())

    def test_install_filters_source_and_force_keeps_existing_local_config(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, target = root / "release", root / "installed" / SKILL_NAME
            release_files = {
                "SKILL.md": "name: eplan-engineering\n",
                "config/eplan-skill.config.example.json": "{}",
                "runtime/prebuilt/eplan2027/EplanApiLauncher.exe": "fixture",
                "scripts/utility.py": "",
                "templates/frames/STANDARD_IEC_A4_LANDSCAPE.fn1": "public frame fixture",
                "templates/frames/CUSTOM_A3.fn1": "additional frame under templates/frames",
                "templates/forms/STANDARD_PANEL_4COL.f18": "public panel report form fixture",
                "templates/forms/CUSTOM_PANEL.f18": "additional form under templates/forms",
            }
            private_files = {
                ".git": "private metadata",
                CONFIG.as_posix(): '{"fromSource":true}',
                "scripts/__pycache__/utility.pyc": "private cache",
                "runtime/local-bin/EplanApiLauncher.exe": "local build",
                "runtime/prebuilt/eplan2027/other.exe": "unapproved binary",
                "templates/customer.ema": "private project asset",
                "templates/customer.fn1": "private plot frame",
                "templates/forms/stray.fn1": "frame inside forms directory is blocked",
                "templates/frames/stray.f18": "form inside frames directory is blocked",
                "templates/forms/private.local.f18": "local form blocked by *.local.* rule",
                "templates/STANDARD_PANEL_4COL.f18": "lookalike outside the public form directory",
                "templates/STANDARD_IEC_A4_LANDSCAPE.fn1": "lookalike outside the public frame directory",
            }
            for name, content in {**release_files, **private_files}.items():
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content, encoding="utf-8")
            script = source / "install-skill.ps1"
            shutil.copyfile(ROOT / script.name, script)

            env = {**os.environ, "LOCALAPPDATA": str(root / "local-app-data")}
            installed = self.run_installer("-Clients", "codex", "-TargetDir", target, script=script, env=env)
            entry, = installed["installations"]
            self.assertEqual(entry["action"], "install", entry)
            for name in release_files:
                self.assertTrue((target / name).is_file(), name)
            for name in private_files:
                self.assertFalse((target / name).exists(), name)

            local = target / CONFIG
            local.write_text('{"fromDestination":true}', encoding="utf-8")
            skipped = self.run_installer("-TargetDir", target, script=script, env=env)
            self.assertEqual(skipped["installations"][0]["action"], "skip-existing")
            upgraded = self.run_installer("-TargetDir", str(target) + os.sep, "-Force", script=script, env=env)
            entry, = upgraded["installations"]
            self.assertEqual(entry["configStatus"], "preserved", entry)
            self.assertEqual(local.read_text(encoding="utf-8"), '{"fromDestination":true}')
            backup = Path(entry["backupPath"])
            self.assertTrue((backup / "SKILL.md").is_file())
            self.assertEqual(backup.parent.parent, root / "local-app-data/eplan-engineering-skill/backups")

    def test_force_upgrade_isolates_backups_prunes_history_and_cleans_legacy(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            skills = root / "skills"
            target, backup_root = skills / SKILL_NAME, root / "backups"
            old_skill = "name: eplan-engineering\n\nOld installation"
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text(old_skill, encoding="utf-8")
            legacy = skills / ("eplan-engineering-install-" + "1" * 32)
            (legacy / "previous").mkdir(parents=True)
            (legacy / "previous/SKILL.md").write_text(old_skill, encoding="utf-8")
            old_backup = backup_root / ("codex-20000101T0000000000000Z-" + "2" * 32)
            other_client = backup_root / ("claude-20000101T0000000000000Z-" + "3" * 32)
            for backup in (old_backup, other_client):
                (backup / "previous").mkdir(parents=True)
                (backup / "previous/SKILL.md").write_text(old_skill, encoding="utf-8")

            options = ("-Clients", "codex", "-TargetDir", target, "-BackupRoot", backup_root, "-Force")
            first, = self.run_installer(*options)["installations"]
            self.assertEqual(first["action"], "replace")
            self.assertEqual(first["cleanedLegacyBackups"], [str(legacy)])
            self.assertEqual(set(skills.iterdir()), {target})
            first_backup = Path(first["backupPath"])
            self.assertEqual((first_backup / "SKILL.md").read_text(encoding="utf-8"), old_skill)
            self.assertTrue(old_backup.is_dir())

            second, = self.run_installer(*options)["installations"]
            second_backup = Path(second["backupPath"])
            self.assertEqual(second["action"], "replace")
            self.assertEqual(second["cleanedLegacyBackups"], [])
            self.assertEqual(set(skills.iterdir()), {target})
            self.assertEqual(set(skills.rglob("SKILL.md")), {target / "SKILL.md"})
            self.assertNotEqual(first_backup, second_backup)
            for backup in (first_backup, second_backup):
                self.assertEqual(backup.parent.parent, backup_root)
                self.assertEqual(backup.name, "previous")
                self.assertRegex(backup.parent.name, r"^codex-\d{8}T\d{13}Z-[a-f0-9]{32}$")
                self.assertTrue((backup / "SKILL.md").is_file())
            self.assertEqual((second_backup / "SKILL.md").read_bytes(), (ROOT / "SKILL.md").read_bytes())
            self.assertEqual((target / MINDSET_GUIDE).read_bytes(), (ROOT / MINDSET_GUIDE).read_bytes())
            self.assertEqual(set(backup_root.iterdir()), {first_backup.parent, second_backup.parent, other_client})

    def test_run_setup_generates_config_and_prepares_runtime_when_detected(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "release"
            (source / "scripts").mkdir(parents=True)
            (source / "config").mkdir()
            (source / "config/eplan-skill.config.example.json").write_text("{}", encoding="utf-8")
            (source / "SKILL.md").write_text("name: eplan-engineering\n", encoding="utf-8")
            script = source / "install-skill.ps1"
            shutil.copyfile(ROOT / script.name, script)
            (source / "scripts/init_local_config.py").write_text(
                "import json, os, sys\n"
                "from pathlib import Path\n"
                "assert sys.argv[1:3] == ['--auto', '--output']\n"
                "binary = 'fixture' if os.environ.get('EPLAN_INSTALLER_TEST_MATCH') else None\n"
                "config = {'eplanPlatformBin': binary, 'eplanVariantBin': binary}\n"
                "Path(sys.argv[3]).write_text(json.dumps(config), encoding='utf-8')\n"
                "print(json.dumps({'config': config}))\n",
                encoding="utf-8",
            )
            (source / "scripts/bootstrap_runtime.py").write_text(
                "import sys\n"
                "from pathlib import Path\n"
                "assert sys.argv[1] == '--config' and sys.argv[3] == '--install-python-deps'\n"
                "assert Path(sys.argv[2]).is_file()\n"
                "print('{}')\n",
                encoding="utf-8",
            )
            env = {**os.environ, "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]}
            for match, status in (("", "skipped-no-matching-eplan"), ("yes", "ready")):
                with self.subTest(status=status):
                    target = root / status / SKILL_NAME
                    env["EPLAN_INSTALLER_TEST_MATCH"] = match
                    receipt = self.run_installer("-TargetDir", target, "-BackupRoot", root / "backups",
                                                 "-RunSetup", script=script, env=env)
                    entry, = receipt["installations"]
                    self.assertEqual(entry["configStatus"], "generated", entry)
                    self.assertEqual(entry["setupStatus"], status, entry)
                    self.assertTrue((target / CONFIG).is_file())

    def run_installer_raw(self, *args, script=ROOT / "install-skill.ps1", env=None, shell=None):
        ps = shell or POWERSHELL
        command = [ps, "-NoProfile", "-NonInteractive"]
        if os.name == "nt":
            command += ["-ExecutionPolicy", "Bypass"]
        return subprocess.run([*command, "-File", str(script), *map(str, args)], env=env,
                              capture_output=True, encoding="utf-8", errors="replace", timeout=45)

    @unittest.skipUnless(os.name == "nt", "Windows NTFS junctions require Windows")
    def test_onedrive_junction_ancestor_allowed_while_reparse_target_rejected(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            real_profile = root / "real-profile"
            real_profile.mkdir()
            profile_junction = root / "OneDriveProfile"
            mklink = subprocess.run(["cmd", "/c", "mklink", "/J", str(profile_junction), str(real_profile)],
                                    capture_output=True, encoding="utf-8", errors="replace")
            self.assertEqual(mklink.returncode, 0, mklink.stdout + mklink.stderr)

            # Installing UNDER a junctioned ancestor (OneDrive / redirected $HOME / %LOCALAPPDATA%) succeeds.
            target = profile_junction / "skills" / SKILL_NAME
            backups = profile_junction / "backups"
            receipt = self.run_installer("-Clients", "codex", "-TargetDir", target, "-BackupRoot", backups)
            entry, = receipt["installations"]
            self.assertTrue(receipt["passed"], receipt)
            self.assertEqual(entry["action"], "install")
            self.assertTrue((target / "SKILL.md").is_file())

            # A junction AT $TargetDir itself must still be rejected.
            real_target = root / "real-target"
            real_target.mkdir()
            reparse_target = root / "link-target"
            mklink2 = subprocess.run(["cmd", "/c", "mklink", "/J", str(reparse_target), str(real_target)],
                                     capture_output=True, encoding="utf-8", errors="replace")
            self.assertEqual(mklink2.returncode, 0, mklink2.stdout + mklink2.stderr)
            failed = self.run_installer_raw("-Clients", "codex", "-TargetDir", reparse_target,
                                            "-BackupRoot", root / "plain-backups")
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("reparse point", (failed.stdout + failed.stderr).lower())

            # A junction inside an existing target's child config dir must be rejected on -Force upgrade.
            real_cfg = root / "real-cfg"
            real_cfg.mkdir()
            (real_cfg / "eplan-skill.config.json").write_text("{}", encoding="utf-8")
            shutil.rmtree(target / "config")
            mklink3 = subprocess.run(["cmd", "/c", "mklink", "/J", str(target / "config"), str(real_cfg)],
                                     capture_output=True, encoding="utf-8", errors="replace")
            self.assertEqual(mklink3.returncode, 0, mklink3.stdout + mklink3.stderr)
            failed_child = self.run_installer_raw("-Clients", "codex", "-TargetDir", target,
                                                  "-BackupRoot", backups, "-Force")
            self.assertNotEqual(failed_child.returncode, 0)
            self.assertIn("reparse point", (failed_child.stdout + failed_child.stderr).lower())

    @unittest.skipUnless(os.name == "nt", "WindowsApps stub & PowerShell 5.1 tests require Windows")
    def test_windowsapps_python_stub_filtered_and_stderr_safe_in_ps51(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            # Fake WindowsApps stub ahead of real Python on PATH (exits non-zero if accidentally invoked)
            stub_dir = root / "Microsoft" / "WindowsApps"
            stub_dir.mkdir(parents=True)
            for stub_name in ("python.exe", "python3.exe"):
                (stub_dir / stub_name).write_bytes(b"MZstub-not-real-python")

            source = root / "release"
            (source / "scripts").mkdir(parents=True)
            (source / "config").mkdir()
            (source / "config/eplan-skill.config.example.json").write_text("{}", encoding="utf-8")
            (source / "SKILL.md").write_text("name: eplan-engineering\n", encoding="utf-8")
            install_script = source / "install-skill.ps1"
            setup_script = source / "setup.ps1"
            shutil.copyfile(ROOT / "install-skill.ps1", install_script)
            shutil.copyfile(ROOT / "setup.ps1", setup_script)
            (source / "scripts/init_local_config.py").write_text(
                "import json, sys\n"
                "from pathlib import Path\n"
                "print('INFO: init stderr noise', file=sys.stderr)\n"
                "config = {'eplanPlatformBin': 'fixture', 'eplanVariantBin': 'fixture'}\n"
                "Path(sys.argv[3]).write_text(json.dumps(config), encoding='utf-8')\n"
                "print(json.dumps({'config': config}))\n",
                encoding="utf-8",
            )
            (source / "scripts/bootstrap_runtime.py").write_text(
                "import json, sys\n"
                "print('WARNING: pip offline warning on stderr', file=sys.stderr)\n"
                "print(json.dumps({'ready': True, 'warnings': ['offline']}))\n",
                encoding="utf-8",
            )
            env = {
                **os.environ,
                "PATH": os.pathsep.join([str(stub_dir), str(Path(sys.executable).parent), os.environ.get("PATH", "")]),
            }
            shells = [sh for sh in (shutil.which("powershell"), shutil.which("pwsh")) if sh]
            seen = []
            for sh in shells:
                key = str(Path(sh).resolve()).lower()
                if key in seen:
                    continue
                seen.append(key)
                with self.subTest(shell=Path(sh).name):
                    target = root / f"out-{len(seen)}" / SKILL_NAME
                    run = self.run_installer_raw("-TargetDir", target, "-BackupRoot", root / f"bk-{len(seen)}",
                                                 "-RunSetup", script=install_script, env=env, shell=sh)
                    self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
                    receipt = json.loads(run.stdout)
                    entry, = receipt["installations"]
                    self.assertEqual(entry["setupStatus"], "ready", entry)

                    setup_run = subprocess.run(
                        [sh, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                         "-File", str(setup_script), "-DryRun"],
                        env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=45,
                    )
                    self.assertEqual(setup_run.returncode, 0, setup_run.stdout + setup_run.stderr)
                    self.assertTrue(json.loads(setup_run.stdout)["ready"])
