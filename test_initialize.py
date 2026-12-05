"""Tests for creating independent plans from a JSON outline."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from io import BytesIO

from dependency_plan import PlanError, read_plan, update_plan
from initialize import BUNDLED_SKILL, SKILL_PATH, SKILL_RELEASE, SKILL_URL, initialize, initialize_repository
from repository_plan import load_repository
from serve import project_info


EXAMPLE = Path(__file__).parent / "examples/community-garden.json"


class InitializerTest(unittest.TestCase):
    def test_fresh_plans_stay_independent(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = initialize(EXAMPLE, root / "first")
            second = initialize(EXAMPLE, root / "second")
            plan = read_plan(first)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(project_info(first.parent)["name"], "Community Garden")
            self.assertFalse(any(task["complete"] for task in plan["tasks"]))
            self.assertEqual([task["id"] for task in plan["tasks"] if not task["requires"]], ["G1", "V1"])
            update_plan(first, plan["revision"], {"G1": {"complete": True}})
            self.assertEqual(read_plan(second), plan)

    def test_existing_snapshot_survives(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "dependency-graph.sql"
            path.write_text("existing plan")
            with self.assertRaisesRegex(PlanError, "already exists"):
                initialize(EXAMPLE, root)
            self.assertEqual(path.read_text(), "existing plan")
            self.assertFalse((root / "execution-plan.json").exists())

    def test_reject_invalid_dependencies_and_completion(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "outline.json"
            for fields in ({"requires": ["G3"]}, {"requires": ["unknown"]}, {"complete": True}):
                with self.subTest(fields=fields):
                    outline = json.loads(EXAMPLE.read_text())
                    outline["tasks"][0].update(fields)
                    source.write_text(json.dumps(outline))
                    with self.assertRaises(PlanError):
                        initialize(source, root / "new")
                    self.assertFalse((root / "new").exists())

    def test_repository_initialization_and_colliding_task_file(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / "plan"
            (destination / "tasks").mkdir(parents=True)
            collision = destination / "tasks/V1.md"
            collision.write_text("keep this")
            with self.assertRaisesRegex(PlanError, "already exists"):
                initialize_repository(EXAMPLE, destination)
            self.assertEqual(list((destination / "tasks").iterdir()), [collision])
            self.assertEqual(collision.read_text(), "keep this")
            self.assertFalse((destination / "plan.json").exists())
            collision.unlink()
            self.assertEqual(initialize_repository(EXAMPLE, destination), destination / "plan.json")
            _, view = load_repository(destination)
            self.assertFalse(any(task["complete"] for task in view["tasks"]))
            self.assertEqual(len(view["tasks"]), 5)
            with self.assertRaisesRegex(PlanError, "already exists"):
                initialize_repository(EXAMPLE, destination)

    def test_installs_skill_at_git_root_and_preserves_existing_copy(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".git").mkdir()
            initialize_repository(EXAMPLE, root / "planning")
            installed = root / SKILL_PATH
            self.assertEqual(installed.read_bytes(), (Path(__file__).parent / BUNDLED_SKILL).read_bytes())
            self.assertFalse((root / "planning" / SKILL_PATH).exists())
            installed.write_text("project customization")
            initialize_repository(EXAMPLE, root / "next-plan")
            self.assertEqual(installed.read_text(), "project customization")

    def test_downloads_pinned_skill_when_local_copy_is_missing(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            content = (Path(__file__).parent / BUNDLED_SKILL).read_bytes()
            with patch("initialize.__file__", str(root / "initialize.py")), patch(
                "initialize.urlopen", return_value=BytesIO(content)
            ) as download, patch(
                "initialize.SKILL_SHA256", hashlib.sha256(content).hexdigest()
            ):
                initialize_repository(EXAMPLE, root / "plan")
            download.assert_called_once_with(SKILL_URL, timeout=15)
            self.assertEqual((root / "plan" / SKILL_PATH).read_bytes(), content)

    def test_release_skill_download_falls_back_offline_and_rejects_mismatch(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch("initialize.urlopen", side_effect=OSError("offline")) as download:
                initialize_repository(EXAMPLE, root / "offline", skill_release="0.3.0")
            self.assertIn("/v0.3.0/", download.call_args.args[0])
            self.assertEqual(
                (root / "offline" / SKILL_PATH).read_bytes(),
                (Path(__file__).parent / BUNDLED_SKILL).read_bytes(),
            )
            with patch("initialize.urlopen", return_value=BytesIO(b"wrong release")):
                with self.assertRaisesRegex(PlanError, "did not match"):
                    initialize_repository(EXAMPLE, root / "mismatch", skill_release="0.3.0")
            self.assertEqual(list((root / "mismatch").iterdir()), [])

    def test_uses_bundled_skill_when_pinned_release_is_older(self):
        published = b"published skill"
        with TemporaryDirectory() as temporary, patch(
            "initialize.urlopen", return_value=BytesIO(published)
        ), patch("initialize.SKILL_SHA256", hashlib.sha256(published).hexdigest()):
            target = Path(temporary) / "plan"
            initialize_repository(EXAMPLE, target, skill_release=SKILL_RELEASE)
            self.assertEqual(
                (target / SKILL_PATH).read_bytes(),
                (Path(__file__).parent / BUNDLED_SKILL).read_bytes(),
            )

    def test_invalid_download_leaves_no_partial_plan(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch("initialize.__file__", str(root / "initialize.py")), patch(
                "initialize.urlopen", return_value=BytesIO(b"invalid")
            ):
                with self.assertRaisesRegex(PlanError, "did not match"):
                    initialize_repository(EXAMPLE, root / "plan")
            self.assertEqual(list((root / "plan").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
