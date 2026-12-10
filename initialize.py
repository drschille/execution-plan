"""Initialize a fresh execution plan from an approved JSON outline."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from dependency_plan import PlanError, SCHEMA, _validate_rows, dump
from repository_plan import PLAN_FILE, TASK_DIR, encode_details, json_bytes, validate_plan
from serve import (
    ASSET_DIR, BOARD_ASSETS, DEFAULT_PROJECT, PLANS_DIR, PROJECT_INFO,
    has_plan, shared_board_directory, unique_object,
)


SNAPSHOT = "dependency-graph.sql"
BUNDLED_SKILL = Path("skills/project-breakdown/SKILL.md")
SKILL_PATH = Path(".agents") / BUNDLED_SKILL
SKILL_RELEASE = "0.5.1"
SKILL_URL = f"https://raw.githubusercontent.com/drschille/execution-plan/v{SKILL_RELEASE}/{BUNDLED_SKILL.as_posix()}"
SKILL_SHA256 = "98eee08a362e3ca423a4669dbb7a2cc6a0e9e45bf2cf6979f015439e93e7ae15"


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


def skill_content(release=None):
    bundled = Path(__file__).resolve().parent / BUNDLED_SKILL
    local_copy = bundled.read_bytes() if bundled.is_file() else None
    if release is None and local_copy is not None:
        return local_copy
    if release is not None and local_copy is None:
        raise PlanError("The executable is missing its release-matched skill.")
    url = SKILL_URL if release is None else SKILL_URL.replace(f"/v{SKILL_RELEASE}/", f"/v{release}/")
    expected = SKILL_SHA256 if local_copy is None else hashlib.sha256(local_copy).hexdigest()
    try:
        with urlopen(url, timeout=5 if local_copy is not None else 15) as response:
            content = response.read(64 * 1024 + 1)
    except OSError as error:
        if local_copy is not None:
            return local_copy
        raise PlanError("Could not fetch the project-breakdown skill from GitHub.") from error
    actual = hashlib.sha256(content).hexdigest()
    if actual != expected:
        # A development checkout can have a newer skill than its pinned release.
        # Keep its bundled instructions when the download is the known release.
        if local_copy is not None and release == SKILL_RELEASE and actual == SKILL_SHA256:
            return local_copy
        raise PlanError("The downloaded project-breakdown skill did not match the release.")
    return content


def install_skill(destination, created, directories, release=None):
    destination = destination.resolve()
    root = next(
        (path for path in (destination, *destination.parents) if (path / ".git").exists()),
        destination,
    )
    skill = root / SKILL_PATH
    parents = tuple(reversed(tuple(SKILL_PATH.parents)[:-1]))
    if any((root / parent).is_symlink() for parent in parents):
        raise PlanError("The skill directory must be inside the project.")
    if os.path.lexists(skill):
        return
    content = skill_content(release)
    for parent in parents:
        directory = root / parent
        try:
            directory.mkdir()
            directories.append(directory)
        except FileExistsError:
            if directory.is_symlink() or not directory.is_dir():
                raise PlanError(f"Cannot install the skill in {directory}.")
    try:
        output = skill.open("xb")
    except FileExistsError:
        return
    created.append(skill)
    with output:
        output.write(content)


def rollback_initialization(created, directories):
    for path in reversed(created):
        path.unlink()
    for directory in reversed(directories):
        if not any(directory.iterdir()):
            directory.rmdir()


def install_board_assets(destination, created):
    missing = [name for name in BOARD_ASSETS if not os.path.lexists(destination / name)]
    if not missing:
        return
    with TemporaryDirectory(prefix=".initialize-board-", dir=destination) as temporary:
        for name in missing:
            staged = Path(temporary) / name
            staged.write_bytes((ASSET_DIR / name).read_bytes())
            target = destination / name
            try:
                os.link(staged, target)
            except FileExistsError:
                continue
            created.append(target)


def update_board_assets(directory):
    """Replace the standard board assets in an existing plan installation."""
    try:
        root = Path(directory).resolve(strict=True)
    except OSError as error:
        raise PlanError(f"Could not find a plan in {directory}.") from error
    if not root.is_dir():
        raise PlanError(f"Could not find a plan in {directory}.")

    if has_plan(root):
        destination = shared_board_directory(root)
    elif root.name == PLANS_DIR:
        destination = root
    elif (root / PLANS_DIR).is_dir():
        destination = root / PLANS_DIR
    else:
        raise PlanError(f"Could not find a plan in {directory}.")

    if destination.is_symlink():
        raise PlanError("The board asset directory must be inside the project.")
    destination = destination.resolve(strict=True)
    if not destination.is_dir() or (
        not has_plan(destination)
        and not any(
            child.is_dir() and not child.is_symlink() and has_plan(child)
            for child in destination.iterdir()
        )
    ):
        raise PlanError(f"Could not find a plan in {directory}.")
    for name in BOARD_ASSETS:
        target = destination / name
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise PlanError(f"Cannot update board asset {target}.")

    with TemporaryDirectory(prefix=".update-board-", dir=destination) as temporary:
        stage = Path(temporary)
        for name in BOARD_ASSETS:
            (stage / name).write_bytes((ASSET_DIR / name).read_bytes())
        for name in BOARD_ASSETS:
            os.replace(stage / name, destination / name)
    return destination


def prepare_project(destination, release):
    destination.mkdir(parents=True, exist_ok=True)
    created, directories = [], []
    try:
        if (destination / ".git").exists() and not has_plan(destination):
            collection = destination / PLANS_DIR
            try:
                collection.mkdir()
                directories.append(collection)
            except FileExistsError:
                if collection.is_symlink() or not collection.is_dir():
                    raise PlanError("The plans directory must be inside the project.")
        install_skill(destination, created, directories, release)
        install_board_assets(shared_board_directory(destination.resolve()), created)
    except (OSError, PlanError):
        rollback_initialization(created, directories)
        raise


def initialize_repository(source, destination, *, skill_release=None):
    """Publish an approved outline as JSON and per-task Markdown."""
    try:
        outline = json.loads(source.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        if not isinstance(outline, dict) or set(outline) != {"project", "areas", "waves", "tasks"}:
            raise PlanError("Provide project, areas, waves, and tasks.")
        if not isinstance(outline["tasks"], list):
            raise PlanError("Provide a list of tasks.")
        plan = {**outline, "version": 1, "tasks": []}
        details = []
        for task in outline["tasks"]:
            required = {"id", "wave", "area", "scope", "title", "criteria", "requires"}
            if not isinstance(task, dict) or required - task.keys() or task.keys() - (
                required | {"description", "notes"}
            ):
                raise PlanError("Each task needs id, wave, area, scope, title, criteria, and requires.")
            narrative = {
                "description": task.get("description", ""),
                "criteria": task["criteria"],
                "notes": task.get("notes", ""),
            }
            details_bytes = encode_details(narrative)
            metadata = {key: value for key, value in task.items() if key not in narrative}
            plan["tasks"].append({**metadata, "complete": False})
            details.append(details_bytes)
        validate_plan(plan)
        plan_bytes = json_bytes(plan)
    except PlanError:
        raise
    except (ValueError, OSError, RecursionError) as error:
        raise PlanError(f"Could not initialize the outline: {error}") from error

    destination.mkdir(parents=True, exist_ok=True)
    if any(os.path.lexists(destination / name) for name in (PLAN_FILE, SNAPSHOT, PROJECT_INFO)):
        raise PlanError("A project plan already exists here. Its files were kept.")
    tasks_dir = destination / TASK_DIR
    if tasks_dir.is_symlink():
        raise PlanError("The tasks directory must be inside the plan directory.")
    directories = []
    created = []
    try:
        with TemporaryDirectory(prefix=".initialize-plan-", dir=destination) as temporary:
            stage = Path(temporary)
            files = []
            for index, task in enumerate(plan["tasks"]):
                name = f"{task['id']}.md"
                staged = stage / name
                staged.write_bytes(details[index])
                files.append((staged, tasks_dir / name))
            staged_plan = stage / PLAN_FILE
            staged_plan.write_bytes(plan_bytes)
            try:
                tasks_dir.mkdir()
                directories.append(tasks_dir)
            except FileExistsError:
                if not tasks_dir.is_dir() or tasks_dir.is_symlink():
                    raise
            for staged, target in files:
                os.link(staged, target)
                created.append(target)
            install_skill(destination, created, directories, skill_release)
            install_board_assets(shared_board_directory(destination.resolve(), standalone=True), created)
            os.link(staged_plan, destination / PLAN_FILE)
            created.append(destination / PLAN_FILE)
    except (OSError, PlanError) as error:
        rollback_initialization(created, directories)
        if isinstance(error, FileExistsError):
            raise PlanError("A project plan file already exists here. Its files were kept.") from error
        raise
    return destination / PLAN_FILE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outline", type=Path, help="approved JSON outline")
    parser.add_argument("directory", type=Path, help="new or existing directory without a plan")
    parser.add_argument("--legacy-sql", action="store_true", help="initialize a SQL snapshot")
    args = parser.parse_args()
    create = initialize if args.legacy_sql else initialize_repository
    try:
        print(create(args.outline, args.directory))
    except (OSError, PlanError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
