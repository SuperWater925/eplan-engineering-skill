"""Verify optional EPLAN MCP bridge documentation and read-only C# audit scripts."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
BRIDGE_DOC = ROOT / "references" / "07-eplan-mcp-bridge.md"
SCRIPTS_DIR = ROOT / "runtime" / "eplan-mcp-scripts"


class McpBridgeAssetsTests(unittest.TestCase):
    def test_bridge_doc_exists_and_is_linked_from_entrypoints(self):
        self.assertTrue(BRIDGE_DOC.is_file())
        bridge_text = BRIDGE_DOC.read_text(encoding="utf-8")
        self.assertIn("Canary-ECAD/eplan-mcp", bridge_text)
        self.assertIn("interruption_audit.cs", bridge_text)
        self.assertIn("corridor_inspect.cs", bridge_text)

        for rel, target in [
            ("SKILL.md", "references/07-eplan-mcp-bridge.md"),
            ("README.md", "references/07-eplan-mcp-bridge.md"),
            ("README_EN.md", "references/07-eplan-mcp-bridge.md"),
            ("references/04-native-workflow-and-qa.md", "07-eplan-mcp-bridge.md"),
        ]:
            content = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(target, content, f"{rel} should link {target}")

    def test_read_only_audit_scripts_have_expected_contract(self):
        readme = (SCRIPTS_DIR / "README.md").read_text(encoding="utf-8")
        for stem in ("interruption_audit", "corridor_inspect"):
            filename = f"{stem}.cs"
            self.assertIn(filename, readme)
            source = (SCRIPTS_DIR / filename).read_text(encoding="utf-8")
            self.assertIn(f"@tool     {stem}", source)
            self.assertIn("@schema   1", source)
            self.assertIn("@writes   false", source)
            self.assertIn("@needs    session", source)
            self.assertIn("public static object Run(ScriptContext ctx)", source)
