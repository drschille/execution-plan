"""Initialize a fresh execution plan from an approved JSON outline."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from dependency_plan import PlanError, SCHEMA, _validate_rows, dump
from serve import DEFAULT_PROJECT, PROJECT_INFO, unique_object


SNAPSHOT = "dependency-graph.sql"


def check_text(value, field):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise PlanError(f"Provide non-empty text for {field}.")
    return value


def populate(db, outline):
    if not isinstance(outline, dict) or outline.keys() != {"project", "areas", "waves", "tasks"}:
        raise PlanError("Provide project, areas, waves, and tasks.")
    project = outline["project"]
    if not isinstance(project, dict) or project.keys() - DEFAULT_PROJECT.keys():
        raise PlanError("Project fields are name, title, workspace, and description.")
    check_text(project.get("name"), "project name")
    check_text(project.get("title"), "project title")
    if any(not isinstance(value, str) or "\0" in value for value in project.values()):
        raise PlanError("Project metadata must be text.")

    for key in ("areas", "waves", "tasks"):
        if not isinstance(outline[key], list) or not outline[key]:
            raise PlanError(f"Provide a non-empty list of {key}.")
    areas = {}
    for index, area in enumerate(outline["areas"]):
        if not isinstance(area, dict) or area.keys() != {"label", "color"}:
            raise PlanError("Each work area needs a label and color.")
        label = check_text(area["label"], "work area label")
        color = area["color"]
        if label in areas or not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            raise PlanError("Work areas require unique labels and six-digit hex colors.")
        areas[label] = index
        db.execute("INSERT INTO areas VALUES (?, ?, ?)", (index, label, color))

    waves = outline["waves"]
    db.executemany("INSERT INTO waves VALUES (?, ?)", (
        (index, check_text(title, "wave title")) for index, title in enumerate(waves, 1)
    ))

    dependencies = []
    for position, task in enumerate(outline["tasks"], 1):
        required = {"id", "wave", "area", "scope", "title", "criteria", "requires"}
        if not isinstance(task, dict) or task.keys() - (required | {"notes"}) or required - task.keys():
            raise PlanError("Each task needs id, wave, area, scope, title, criteria, and requires.")
        task_id = check_text(task["id"], "task ID")
        wave = task["wave"]
        area = task["area"]
        if type(wave) is not int or not 1 <= wave <= len(waves):
            raise PlanError(f"{task_id} must reference a numbered wave.")
        if not isinstance(area, str) or area not in areas:
            raise PlanError(f"{task_id} must reference a work area by label.")
        if task["scope"] not in ("S", "M", "L"):
            raise PlanError(f"{task_id} must have scope S, M, or L.")
        prerequisites = task["requires"]
        if not isinstance(prerequisites, list):
            raise PlanError(f"{task_id} must have a list of prerequisite IDs.")
        notes = task.get("notes", "")
        if not isinstance(notes, str):
            raise PlanError(f"{task_id} notes must be text.")
        dependencies.extend((task_id, check_text(parent, "prerequisite ID")) for parent in prerequisites)
        db.execute("INSERT INTO tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)", (
            position, task_id, wave, areas[area], task["scope"],
            check_text(task["title"], "task title"),
            check_text(task["criteria"], "acceptance criteria"),
            notes,
        ))
    db.executemany("INSERT INTO prerequisites VALUES (?, ?, ?)", (
        (index, task_id, parent) for index, (task_id, parent) in enumerate(dependencies, 1)
    ))
    _validate_rows(db)
    return project


def initialize(source, destination):
    try:
        outline = json.loads(source.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(SCHEMA)
            project = populate(db, outline)
            snapshot = dump(db)
    except (ValueError, OSError, RecursionError, sqlite3.Error) as error:
        if isinstance(error, PlanError):
            raise
        raise PlanError(f"Could not initialize the outline: {error}") from error

    metadata = (json.dumps(project, ensure_ascii=True, indent=2) + "\n").encode("utf-8")
    destination.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for path, contents in ((destination / PROJECT_INFO, metadata), (destination / SNAPSHOT, snapshot)):
            with path.open("xb") as target:
                created.append(path)
                target.write(contents)
    except OSError as error:
        for path in created:
            path.unlink()
        if isinstance(error, FileExistsError):
            raise PlanError("A project plan already exists here. Its files were kept.") from error
        raise
    return destination / SNAPSHOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outline", type=Path, help="approved JSON outline")
    parser.add_argument("directory", type=Path, help="new or existing directory without a plan")
    args = parser.parse_args()
    try:
        print(initialize(args.outline, args.directory))
    except (OSError, PlanError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
