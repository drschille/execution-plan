"""Tests for the shared command-line interface."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from execution_plan_cli import main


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

    def test_browser_launch_modes(self):
        for args, opens, serves in (
            (["serve"], True, True),
            (["init"], True, True),
            (["init", "--outline", "outline.json"], True, True),
            (["serve", "--no-open"], False, True),
            (["init", "--no-open"], False, True),
            (["serve", "--open"], True, True),
            (["init", "--open", "--no-serve"], False, False),
        ):
            with self.subTest(args=args), patch("execution_plan_cli.prepare_project"), patch(
                "execution_plan_cli.initialize_repository"
            ), patch("execution_plan_cli.graph_server") as create_server, patch(
                "execution_plan_cli.webbrowser.open", side_effect=OSError("Browser unavailable")
            ) as open_browser, redirect_stdout(StringIO()) as output:
                server = create_server.return_value
                server.server_port = 8765
                self.assertEqual(main(args), 0)
                if opens:
                    open_browser.assert_called_once_with("http://127.0.0.1:8765/")
                else:
                    open_browser.assert_not_called()
                if serves:
                    server.serve_forever.assert_called_once()
                    self.assertIn("Open http://127.0.0.1:8765/", output.getvalue())
                else:
                    create_server.assert_not_called()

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

    def test_update_refreshes_assets_without_changing_plan_data(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary) / "plan"
            outline = ROOT / "examples/community-garden.json"
            result = self.command("init", str(directory), "--outline", str(outline), "--no-serve")
            self.assertEqual(result.returncode, 0, result.stderr)
            plan_before = (directory / "plan.json").read_bytes()
            task_before = (directory / "tasks/G1.md").read_bytes()
            for name in ("dependency-graph.html", "dependency-graph.css", "dependency-graph.js"):
                (directory / name).write_text("outdated board asset")

            result = self.command("update", str(directory))

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Updated board assets", result.stdout)
            self.assertEqual((directory / "plan.json").read_bytes(), plan_before)
            self.assertEqual((directory / "tasks/G1.md").read_bytes(), task_before)
            for name in ("dependency-graph.html", "dependency-graph.css", "dependency-graph.js"):
                self.assertEqual((directory / name).read_bytes(), (ROOT / name).read_bytes())

    def test_update_accepts_project_root_for_shared_plan_assets(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary) / "project"
            directory = root / "plans" / "demo"
            outline = ROOT / "examples/community-garden.json"
            result = self.command("init", str(directory), "--outline", str(outline), "--no-serve")
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("dependency-graph.html", "dependency-graph.css", "dependency-graph.js"):
                (root / "plans" / name).write_text("outdated board asset")

            result = self.command("update", str(root))

            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ("dependency-graph.html", "dependency-graph.css", "dependency-graph.js"):
                self.assertEqual((root / "plans" / name).read_bytes(), (ROOT / name).read_bytes())
