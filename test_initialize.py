"""Tests for creating independent plans from a JSON outline."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from dependency_plan import PlanError, read_plan, update_plan
from initialize import initialize, initialize_repository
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


if __name__ == "__main__":
    unittest.main()
