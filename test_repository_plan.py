import tempfile
import unittest
from pathlib import Path

from dependency_plan import PlanError
from repository_plan import encode_details, json_bytes, load_repository


class RepositoryPlanTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "tasks").mkdir()
        self.details = {"description": "Try **Markdown**.", "criteria": "- Ship it.", "notes": ""}
        self.plan = {
            "version": 1,
            "project": {"name": "Example", "title": "Plan"},
            "areas": [{"label": "Core", "color": "#ffffff"}],
            "waves": ["Start", "Finish"],
            "tasks": [
                {"id": "A", "title": "Start", "wave": 1, "area": "Core",
                 "scope": "S", "requires": [], "complete": False},
                {"id": "B", "title": "Finish", "wave": 2, "area": "Core",
                 "scope": "M", "requires": ["A"], "complete": False},
            ],
        }
        for task in self.plan["tasks"]:
            (self.root / "tasks" / f"{task['id']}.md").write_bytes(encode_details(self.details))

    def read(self):
        (self.root / "plan.json").write_bytes(json_bytes(self.plan))
        return load_repository(self.root)

    def test_round_trip_and_missing_markdown(self):
        plan, view = self.read()
        self.assertEqual(plan, self.plan)
        self.assertEqual(view["tasks"][0]["description"], self.details["description"])
        (self.root / "tasks/A.md").unlink()
        with self.assertRaisesRegex(PlanError, "tasks/A.md"):
            self.read()

    def test_invalid_task_metadata(self):
        task = self.plan["tasks"][1]
        for field, value in (
            ("id", "../B"), ("id", "a"), ("wave", 0), ("wave", 1),
            ("requires", ["missing"]), ("requires", ["A", "A"]),
        ):
            with self.subTest(field=field, value=value):
                old = task[field]
                task[field] = value
                try:
                    with self.assertRaises(PlanError):
                        self.read()
                finally:
                    task[field] = old
