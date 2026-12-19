"""Exercise installation and failure handling without touching user configuration."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from catalog import Invalid, catalog
from skillx import CONTRACT, END, SKILL_ROOTS, START, STATE, manage

FIXTURES = ROOT / "tests/fixtures/skills"
SKILL = "preserve-focus"


class InstallationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temp = Path(temporary.name)
        self.project = self.temp / "project"
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)

    def run_manage(self, agent, action="install", source=FIXTURES):
        return manage(self.project, agent, action, source)

    def test_every_adapter_installs_updates_and_uninstalls(self):
        for agent, route in (("codex", "AGENTS.md"), ("claude", "CLAUDE.md"), ("hermes", "AGENTS.md")):
            with self.subTest(agent=agent):
                instruction = self.project / route
                original = b"# Project guidance\r\n\r\nKeep this exact.\r\nTrailing bytes"
                instruction.write_bytes(original)
                self.assertEqual(self.run_manage(agent, "status"), ("not installed", route, 0))
                self.assertEqual(self.run_manage(agent), ("installed", route, 1))
                installed = instruction.read_bytes()
                self.assertTrue(installed.startswith(original))
                self.assertIn(CONTRACT.read_bytes().rstrip().replace(b"\n", b"\r\n"), installed)
                self.assertEqual(installed.count(START), 1)
                native = self.project / SKILL_ROOTS[agent] / SKILL
                for source in (FIXTURES / SKILL).rglob("*"):
                    if source.is_file():
                        self.assertEqual((native / source.relative_to(FIXTURES / SKILL)).read_bytes(), source.read_bytes())
                state = (self.project / STATE).read_bytes()
                self.assertEqual(self.run_manage(agent, "status"), ("installed", route, 1))
                self.run_manage(agent)
                self.assertEqual(instruction.read_bytes(), installed)
                self.assertEqual((self.project / STATE).read_bytes(), state)
                custom_contract = self.temp / "contract.md"
                custom_contract.write_text("## Skillx routing\n\nUpdated instructions.\n", encoding="utf-8")
                modified = self.temp / f"{agent}-skills"
                shutil.copytree(FIXTURES, modified)
                (modified / SKILL / "references/checklist.md").write_text("Updated fixture.", encoding="utf-8")
                suffix = b"\r\nWritten by the user after installation.\r\n"
                instruction.write_bytes(installed + suffix)
                with patch("skillx.CONTRACT", custom_contract):
                    self.assertIn("update available", self.run_manage(agent, "status")[0])
                    self.run_manage(agent, source=modified)
                    self.assertIn(b"Updated instructions.", instruction.read_bytes())
                    self.assertEqual(instruction.read_bytes().count(START), 1)
                    self.assertEqual((native / "references/checklist.md").read_text(), "Updated fixture.")
                self.assertEqual(self.run_manage(agent, "remove"), ("removed", route, 0))
                self.assertEqual(instruction.read_bytes(), original + suffix)
                self.assertFalse(native.exists())
                self.assertFalse((self.project / STATE).exists())
                self.run_manage(agent, "remove")
                instruction.unlink()

    def test_shared_routing_and_empty_catalog(self):
        for order in (("claude", "hermes", "codex"), ("codex", "hermes", "claude")):
            with self.subTest(order=order):
                for agent in order:
                    self.assertEqual(self.run_manage(agent, source=ROOT / "skills")[2], 0)
                route = self.project / "AGENTS.md"
                self.assertEqual(route.read_bytes().count(START), 1)
                self.run_manage("hermes", "remove")
                self.assertEqual(route.read_bytes().count(START), 1)
                self.run_manage("codex", "remove")
                self.assertFalse(route.exists())
                self.assertTrue((self.project / "CLAUDE.md").exists())
                self.run_manage("claude", "remove")
                self.assertFalse((self.project / "CLAUDE.md").exists())

    def test_claude_uses_existing_instruction_file(self):
        directory = self.project / ".claude"
        directory.mkdir()
        route = directory / "CLAUDE.md"
        route.write_bytes(b"Keep this.")
        self.assertEqual(self.run_manage("claude")[1], ".claude/CLAUDE.md")
        self.assertFalse((self.project / "CLAUDE.md").exists())
        self.run_manage("claude", "remove")
        self.assertEqual(route.read_bytes(), b"Keep this.")

    def test_claude_preserves_preexisting_agents_fallback(self):
        existing = self.project / "AGENTS.md"
        existing.write_bytes(b"Existing project guidance.")
        self.run_manage("codex")
        self.run_manage("claude")
        self.assertIn(b"@AGENTS.md", (self.project / "CLAUDE.md").read_bytes())
        self.run_manage("codex", "remove")
        self.run_manage("claude", "remove")
        self.assertEqual(existing.read_bytes(), b"Existing project guidance.")

    def test_created_instruction_file_survives_later_user_edits(self):
        self.run_manage("codex")
        instruction = self.project / "AGENTS.md"
        instruction.write_bytes(instruction.read_bytes() + b"# User content\n")
        self.run_manage("codex", "remove")
        self.assertEqual(instruction.read_bytes(), b"# User content\n")

    def test_malformed_and_unowned_blocks_fail_closed(self):
        self.run_manage("codex")
        instruction = self.project / "AGENTS.md"
        successful = instruction.read_bytes()
        for replacement in (
            successful.replace(END, b""),
            successful + successful,
            successful.replace(END, END + b" trailing"),
            successful.replace(END, b"Unexpected user text.\n" + END),
        ):
            instruction.write_bytes(replacement)
            for action in ("install", "status", "remove"):
                with self.assertRaisesRegex(Invalid, "routing"):
                    self.run_manage("codex", action)
                self.assertEqual(instruction.read_bytes(), replacement)
        (self.project / STATE).unlink()
        instruction.write_bytes(successful)
        with self.assertRaisesRegex(Invalid, "unowned"):
            self.run_manage("codex")

    def test_native_priority_conflicts_are_reported(self):
        for agent, name in (("codex", "AGENTS.override.md"), ("hermes", "HERMES.md"), ("hermes", "CLAUDE.md")):
            path = self.project / name
            path.write_bytes(b"User guidance")
            with self.assertRaisesRegex(Invalid, "override or be shadowed"):
                self.run_manage(agent)
            self.assertEqual(path.read_bytes(), b"User guidance")
            path.unlink()

    def test_preexisting_skill_and_user_edits_are_protected(self):
        native = self.project / SKILL_ROOTS["codex"] / SKILL
        native.mkdir(parents=True)
        owned = native / "user.md"
        owned.write_bytes(b"User content.")
        with self.assertRaisesRegex(Invalid, "already exists"):
            self.run_manage("codex")
        self.assertEqual(owned.read_bytes(), b"User content.")
        self.assertFalse((self.project / "AGENTS.md").exists())
        shutil.rmtree(native)
        self.run_manage("codex")
        owned.write_bytes(b"User content.")
        for action in ("install", "status", "remove"):
            with self.assertRaisesRegex(Invalid, "missing or changed"):
                self.run_manage("codex", action)
        self.assertEqual(owned.read_bytes(), b"User content.")

    def test_links_and_unsafe_state_paths_are_rejected(self):
        outside = self.temp / "outside"
        outside.mkdir()
        link = self.project / ".agents"
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(Invalid, "unexpected file type"):
            self.run_manage("codex")
        self.assertEqual(list(outside.iterdir()), [])
        link.unlink()
        self.run_manage("codex")
        state = self.project / STATE
        forged = json.loads(state.read_bytes())
        digest = forged["agents"]["codex"]["skills"].pop(SKILL)
        forged["agents"]["codex"]["skills"]["../../outside"] = digest
        state.write_text(json.dumps(forged), encoding="utf-8")
        with self.assertRaisesRegex(Invalid, "invalid skill entry"):
            self.run_manage("codex", "remove")

    def test_lock_refuses_concurrent_access(self):
        lock = self.project / ".skillx.lock"
        lock.mkdir()
        with self.assertRaisesRegex(Invalid, "busy or interrupted"):
            self.run_manage("codex")
        self.assertTrue(lock.is_dir())

    def test_failed_write_rolls_back_published_assets(self):
        native = self.project / SKILL_ROOTS["codex"] / SKILL
        instructions = self.project / "AGENTS.md"
        instructions.write_bytes(b"Original user content.")
        real_replace = Path.replace

        def fail_state_write(source, target):
            if target.name == STATE.name:
                raise OSError("simulated write failure")
            return real_replace(source, target)

        with patch.object(Path, "replace", fail_state_write):
            with self.assertRaisesRegex(OSError, "simulated write failure"):
                self.run_manage("codex")
        self.assertFalse(native.exists())
        self.assertEqual(instructions.read_bytes(), b"Original user content.")
        self.assertFalse((self.project / STATE).exists())
        self.run_manage("codex")
        self.assertTrue(native.is_dir())

    def test_cli_rejects_unknown_agent_and_reports_fixture_paths(self):
        prefix = [sys.executable, str(ROOT / "scripts/skillx.py"), "install", "--project", str(self.project)]
        result = subprocess.run(prefix + ["--agent", "unknown"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        result = subprocess.run(
            prefix + ["--agent", "hermes", "--skills-dir", str(FIXTURES)], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(".hermes/skills", result.stdout)
        self.assertIn("require trust", result.stdout)


class CatalogTest(unittest.TestCase):
    def test_required_unique_and_matching_metadata(self):
        examples = (
            ("description: Test.", "invalid skill name"),
            ("name: other-name\ndescription: Test.", "directory mismatch"),
            ("name: valid-name\nname: valid-name\ndescription: Test.", "duplicate"),
            ("name: valid-name", "expected a description"),
            ("name: valid-name\ndescription: ''", "expected a description"),
        )
        with tempfile.TemporaryDirectory() as temp:
            skill = Path(temp) / "valid-name"
            skill.mkdir()
            for frontmatter, message in examples:
                with self.subTest(frontmatter=frontmatter):
                    (skill / "SKILL.md").write_text(f"---\n{frontmatter}\n---\n\nTask.\n", encoding="utf-8")
                    with self.assertRaisesRegex(Invalid, message):
                        catalog(Path(temp))

    def test_catalog_rejects_symlinked_assets(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "skills"
            shutil.copytree(FIXTURES, root)
            (root / SKILL / "pointer").symlink_to(FIXTURES / SKILL / "SKILL.md")
            with self.assertRaisesRegex(Invalid, "symlink or special file"):
                catalog(root)


if __name__ == "__main__":
    unittest.main()
