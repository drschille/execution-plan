"""Tests for the local execution plan tooling."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dependency_plan import PlanError, StalePlan, read_plan, update_plan
from initialize import initialize


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "dependency-graph.sql"
        initialize(Path(__file__).parent / "examples/community-garden.json", self.path.parent)
        self.initial = read_plan(self.path)
        self.initial_sql = self.path.read_bytes()

    def test_seed_graph(self):
        tasks = self.initial["tasks"]
        self.assertEqual(len(tasks), 5)
        self.assertEqual(len(self.initial["waves"]), 3)
        self.assertEqual(sum(len(task["requires"]) for task in tasks), 5)
        self.assertFalse(any(task["complete"] for task in tasks))

    def test_edit_roundtrip_and_stable_dump(self):
        fields = {"title": "Worker's first task", "criteria": "Ready", "notes": "a\nb", "complete": True}
        saved = update_plan(self.path, self.initial["revision"], {"G1": fields})
        self.assertEqual(read_plan(self.path), saved)
        task = next(task for task in saved["tasks"] if task["id"] == "G1")
        self.assertEqual({field: task[field] for field in fields}, fields)
        snapshot = self.path.read_bytes()
        self.assertEqual(update_plan(self.path, saved["revision"], {"G1": fields}), saved)
        self.assertEqual(self.path.read_bytes(), snapshot)

    def test_stale_update_preserves_newer_snapshot(self):
        revision = self.initial["revision"]
        newer = update_plan(self.path, revision, {"G1": {"title": "Saved title"}})
        with self.assertRaises(StalePlan):
            update_plan(self.path, revision, {"G1": {"title": "Stale title"}})
        self.assertEqual(read_plan(self.path), newer)

    def test_invalid_batch_and_failed_replace_leave_snapshot_intact(self):
        revision = self.initial["revision"]
        with self.assertRaises(PlanError):
            update_plan(self.path, revision, {"G1": {"complete": True}, "unknown": {"notes": ""}})
        with self.assertRaises(PlanError):
            update_plan(self.path, revision, {"G1": {"complete": 1}})
        with patch("dependency_plan.os.replace", side_effect=OSError("replace failed")):
            with self.assertRaisesRegex(OSError, "replace failed"):
                update_plan(self.path, revision, {"G1": {"notes": "Failed replacement test"}})
        self.assertEqual(self.path.read_bytes(), self.initial_sql)
        self.assertFalse(list(self.path.parent.glob(".dependency-graph.sql.*")))

    def test_corrupt_snapshot_stays_intact(self):
        invalid = self.initial_sql + b"INSERT INTO prerequisites VALUES(9999,'G1','unknown');\n"
        self.path.write_bytes(invalid)
        with self.assertRaises(PlanError):
            read_plan(self.path)
        self.assertEqual(self.path.read_bytes(), invalid)


if __name__ == "__main__":
    unittest.main()
