"""Tests for the shared command-line interface."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parent


class CommandTest(unittest.TestCase):
    def command(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "execution_plan_cli.py"), *args],
            capture_output=True, text=True,
        )

    def test_version_and_invalid_arguments(self):
        version = self.command("--version")
        self.assertEqual(version.returncode, 0)
        self.assertRegex(version.stdout, r"execution-plan \d+\.\d+\.\d+")
        self.assertEqual(self.command("unknown").returncode, 2)

    def test_outline_validation_and_existing_plan_protection(self):
        outline = ROOT / "examples/community-garden.json"
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            invalid = directory / "invalid.json"
            invalid.write_text("{}")
            target = directory / "plan"
            result = self.command("init", str(target), "--outline", str(invalid))
            self.assertEqual(result.returncode, 1)
            self.assertFalse((target / "plan.json").exists())
            args = ("init", str(target), "--outline", str(outline), "--no-serve")
            self.assertEqual(self.command(*args).returncode, 0)
            previous = (target / "plan.json").read_bytes()
            self.assertEqual(self.command(*args).returncode, 1)
            self.assertEqual((target / "plan.json").read_bytes(), previous)

    def test_prepare_without_outline_does_not_create_a_plan(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            result = self.command("init", str(directory), "--no-serve")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("execution-plan serve", result.stdout)
            self.assertTrue((directory / ".agents/skills/project-breakdown/SKILL.md").is_file())
            self.assertFalse((directory / "plan.json").exists())
            for name in ("dependency-graph.html", "dependency-graph.css", "dependency-graph.js"):
                self.assertEqual((directory / name).read_bytes(), (ROOT / name).read_bytes())
            script = directory / "dependency-graph.js"
            script.write_text("// Project-specific script")
            result = self.command("init", str(directory), "--no-serve")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(script.read_text(), "// Project-specific script")

    def test_prepare_repository_root_uses_shared_plans_directory(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".git").mkdir()
            result = self.command("init", str(root), "--no-serve")
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("dependency-graph.html", "dependency-graph.css", "dependency-graph.js"):
                self.assertEqual((root / "plans" / name).read_bytes(), (ROOT / name).read_bytes())
                self.assertFalse((root / name).exists())
