"""Read versioned JSON plans and their Markdown task details."""

import fcntl
import hashlib
import json
from pathlib import Path
import re

from dependency_plan import PlanError, StalePlan, _replace_snapshot, _validate_fields

PLAN_FILE = "plan.json"
TASK_DIR = "tasks"
CONFIG_FILE = "plan-config.json"
PROJECT_FIELDS = {"name", "title", "workspace", "description"}
TASK_FIELDS = {"id", "title", "wave", "area", "scope", "requires", "complete"}
SECTIONS = {"Description": "description", "Acceptance criteria": "criteria", "Notes": "notes"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise PlanError(f"Duplicate JSON key: {key}.")
        result[key] = value
    return result


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def text(value):
    return isinstance(value, str) and not any(
        char == "\0" or "\ud800" <= char <= "\udfff" for char in value
    )


def required_text(value):
    return text(value) and bool(value.strip())


def validate_plan(plan):
    if not isinstance(plan, dict) or set(plan) != {"version", "project", "areas", "waves", "tasks"}:
        raise PlanError("Expected version, project, areas, waves, and tasks.")
    if type(plan["version"]) is not int or plan["version"] != 1:
        raise PlanError("Unsupported plan version.")
    project = plan["project"]
    if (
        not isinstance(project, dict) or project.keys() - PROJECT_FIELDS
        or not all(required_text(project.get(key)) for key in ("name", "title"))
        or not all(text(value) for value in project.values())
    ):
        raise PlanError("Invalid project metadata.")
    if any(not isinstance(plan[key], list) or not plan[key] for key in ("areas", "waves", "tasks")):
        raise PlanError("Expected non-empty lists of areas, waves, and tasks.")

    areas = {}
    for area in plan["areas"]:
        if (
            not isinstance(area, dict) or set(area) != {"label", "color"}
            or not required_text(area["label"]) or area["label"] in areas
            or not isinstance(area["color"], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", area["color"])
        ):
            raise PlanError("Work areas require unique labels and six-digit hex colors.")
        areas[area["label"]] = len(areas)
    if not all(required_text(wave) for wave in plan["waves"]):
        raise PlanError("Wave titles must be non-empty text.")

    waves_by_task = {}
    filenames = set()
    for task in plan["tasks"]:
        if not isinstance(task, dict) or set(task) != TASK_FIELDS:
            raise PlanError("Invalid task metadata fields.")
        task_id = task["id"]
        if (
            not isinstance(task_id, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", task_id)
            or task_id.lower() in filenames
        ):
            raise PlanError(f"Duplicate or unsafe task ID: {task_id!r}.")
        wave = task["wave"]
        if type(wave) is not int or not 1 <= wave <= len(plan["waves"]):
            raise PlanError(f"{task_id} must reference a numbered wave.")
        if not isinstance(task["area"], str) or task["area"] not in areas:
            raise PlanError(f"{task_id} must reference a work area.")
        if task["scope"] not in ("S", "M", "L"):
            raise PlanError(f"{task_id} must have scope S, M, or L.")
        _validate_fields({"title": task["title"], "complete": task["complete"]})
        requires = task["requires"]
        if (
            not isinstance(requires, list) or not all(isinstance(parent, str) for parent in requires)
            or len(set(requires)) != len(requires)
        ):
            raise PlanError(f"{task_id} must have a list of unique prerequisite IDs.")
        waves_by_task[task_id] = wave
        filenames.add(task_id.lower())

    for task in plan["tasks"]:
        for parent in task["requires"]:
            if parent not in waves_by_task or waves_by_task[parent] >= task["wave"]:
                raise PlanError(f"{task['id']} prerequisite {parent!r} must be a task in an earlier wave.")
    return areas


def validate_details(details):
    _validate_fields({key: details[key] for key in ("criteria", "notes")})
    _validate_fields({"notes": details["description"]})
    if any(
        line.strip() in {f"# {heading}" for heading in SECTIONS}
        for value in details.values() for line in value.splitlines()
    ):
        raise PlanError("Task details cannot contain reserved section headings.")


def encode_details(details):
    validate_details(details)
    return ("\n\n".join(
        f"# {heading}\n\n{details[key].strip()}"
        for heading, key in SECTIONS.items()
    ).rstrip() + "\n").encode("utf-8")


def decode_details(content):
    sections = {}
    current = None
    for line in content.decode("utf-8").splitlines():
        heading = line.removeprefix("# ").rstrip() if line.startswith("# ") else None
        if heading in SECTIONS:
            current = SECTIONS[heading]
            if current in sections:
                raise PlanError(f"Duplicate Markdown section: {heading}.")
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
        elif line.strip():
            raise PlanError("Task Markdown must start with a section heading.")
    if not {"description", "criteria"} <= sections.keys():
        raise PlanError("Task Markdown needs Description and Acceptance criteria sections.")
    details = {key: "\n".join(sections.get(key, [])).strip() for key in SECTIONS.values()}
    validate_details(details)
    return details


def project_path(root, relative):
    root = root.resolve()
    candidate = Path(relative)
    if candidate.is_absolute():
        raise PlanError("Project paths must be relative.")
    path = (root / candidate).resolve()
    if not path.is_relative_to(root):
        raise PlanError(f"Project path escapes the plan directory: {relative}.")
    return path


def load_config(root):
    try:
        content = project_path(root, CONFIG_FILE).read_bytes()
    except FileNotFoundError:
        return {}, b""
    except OSError as error:
        raise PlanError(f"Could not read {CONFIG_FILE}: {error}") from error
    try:
        config = json.loads(content.decode("utf-8"), object_pairs_hook=unique_object)
    except (ValueError, RecursionError) as error:
        raise PlanError(f"Invalid {CONFIG_FILE}: {error}") from error
    if not isinstance(config, dict) or config.keys() - {"layout", "stylesheet", "agents"}:
        raise PlanError("Plan configuration accepts layout, stylesheet, and agents.")
    for key in ("layout", "stylesheet"):
        if key in config:
            if not required_text(config[key]):
                raise PlanError(f"Expected a project-relative path for {key}.")
            project_path(root, config[key])
    agents = config.get("agents", {})
    if not isinstance(agents, dict) or agents.keys() - {"areas", "tasks"}:
        raise PlanError("Agent assignments accept areas and tasks.")
    for names in agents.values():
        if not isinstance(names, dict) or not all(required_text(agent) for agent in names.values()):
            raise PlanError("Agent assignments require non-empty agent names.")
    return config, content


def load_repository(root):
    try:
        content = project_path(root, PLAN_FILE).read_bytes()
        plan = json.loads(content.decode("utf-8"), object_pairs_hook=unique_object)
        areas = validate_plan(plan)
        revision = hashlib.sha256(content)
        config, config_bytes = load_config(root)
        revision.update(hashlib.sha256(config_bytes).digest())
        agents = config.get("agents", {})
        by_area, by_task = agents.get("areas", {}), agents.get("tasks", {})
        tasks = []
        for task in plan["tasks"]:
            relative = f"{TASK_DIR}/{task['id']}.md"
            try:
                markdown = project_path(root, relative).read_bytes()
                details = decode_details(markdown)
            except (OSError, UnicodeError, PlanError) as error:
                raise PlanError(f"Could not read {relative}: {error}") from error
            revision.update(hashlib.sha256(markdown).digest())
            tasks.append({
                **task, **details, "area": areas[task["area"]],
                "agent": by_task.get(task["id"], by_area.get(task["area"])),
            })
        view = {
            "format": "repository",
            "revision": revision.hexdigest(),
            "areas": [(area["label"], area["color"]) for area in plan["areas"]],
            "waves": plan["waves"],
            "tasks": tasks,
        }
        return plan, view
    except PlanError:
        raise
    except (OSError, ValueError, RecursionError) as error:
        raise PlanError(f"Could not load a valid repository plan: {error}") from error


def save_repository(root, revision, task_id, base, changes):
    """Save a task patch to one file under the repository's plan lock."""
    if not isinstance(revision, str) or not isinstance(task_id, str) or not isinstance(base, dict) or not isinstance(changes, dict):
        raise PlanError("Supply a task ID, base values, and changed values.")
    if not changes or base.keys() != changes.keys():
        raise PlanError("Supply a base value for each changed field.")
    fields = set(changes)
    metadata_fields = {"title", "scope", "complete"}
    detail_fields = set(SECTIONS.values())
    if fields <= metadata_fields:
        _validate_fields(base)
        _validate_fields(changes)
    elif fields <= detail_fields:
        for values in (base, changes):
            for key, value in values.items():
                _validate_fields({("notes" if key == "description" else key): value})
        changes = {key: value.strip() for key, value in changes.items()}
    else:
        raise PlanError("Save task metadata and Markdown details in separate operations.")

    lock_path = project_path(root, f"{PLAN_FILE}.lock")
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        plan, view = load_repository(root)
        current = next((task for task in view["tasks"] if task["id"] == task_id), None)
        if current is None:
            raise PlanError(f"Unknown task ID: {task_id}.")
        conflicts = [
            key for key, value in changes.items()
            if current[key] != base[key] and current[key] != value
        ]
        if conflicts:
            names = ", ".join(sorted(conflicts))
            raise StalePlan(f"The saved task changed in {names}. Review the saved values before retrying.")
        if all(current[key] == value for key, value in changes.items()):
            return view
        if fields <= metadata_fields:
            task = next(task for task in plan["tasks"] if task["id"] == task_id)
            task.update(changes)
            path = project_path(root, PLAN_FILE)
            content = json_bytes(plan)
        else:
            details = {key: current[key] for key in detail_fields}
            details.update(changes)
            path = project_path(root, f"{TASK_DIR}/{task_id}.md")
            content = encode_details(details)
        _replace_snapshot(path, content)
        return load_repository(root)[1]
