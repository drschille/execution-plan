"""Read and update the execution plan's project-local SQLite snapshot."""

from contextlib import closing
from pathlib import Path
import fcntl
import hashlib
import os
import sqlite3
import tempfile


class PlanError(ValueError):
    """A plan could not be read or a proposed change was invalid."""


class StalePlan(PlanError):
    """The snapshot changed since the client last read it."""


SCHEMA = """
CREATE TABLE areas (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL,
    color TEXT NOT NULL
);
CREATE TABLE waves (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL
);
CREATE TABLE tasks (
    position INTEGER PRIMARY KEY,
    id TEXT UNIQUE NOT NULL,
    wave INTEGER NOT NULL REFERENCES waves(id),
    area INTEGER NOT NULL REFERENCES areas(id),
    scope TEXT NOT NULL CHECK (scope IN ('S', 'M', 'L')),
    title TEXT NOT NULL,
    criteria TEXT NOT NULL,
    notes TEXT NOT NULL,
    complete INTEGER NOT NULL CHECK (complete IN (0, 1))
);
CREATE TABLE prerequisites (
    position INTEGER PRIMARY KEY,
    task TEXT NOT NULL REFERENCES tasks(id),
    prerequisite TEXT NOT NULL REFERENCES tasks(id),
    UNIQUE (task, prerequisite)
);
"""
TEXT_LIMIT = 8192
EDIT_FIELDS = ("title", "criteria", "notes", "complete")


def _schema(connection):
    return connection.execute(
        "SELECT type, name, sql FROM sqlite_master ORDER BY type, name"
    ).fetchall()


def _expected_schema():
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.executescript(SCHEMA)
        return _schema(connection)


EXPECTED_SCHEMA = _expected_schema()


def dump(connection):
    # Each table has an integer primary key, which gives the dump stable row order.
    return ("\n".join(connection.iterdump()) + "\n").encode("utf-8")


def _validate_rows(connection):
    if _schema(connection) != EXPECTED_SCHEMA:
        raise PlanError("The SQL snapshot has an unexpected schema.")
    if connection.execute("PRAGMA foreign_key_check").fetchone():
        raise PlanError("The SQL snapshot contains dangling references.")
    if connection.execute("""
        SELECT 1
        FROM prerequisites p
        JOIN tasks dependent ON p.task = dependent.id
        JOIN tasks required ON p.prerequisite = required.id
        WHERE required.wave >= dependent.wave
        LIMIT 1
    """).fetchone():
        raise PlanError("Prerequisites must be in earlier waves.")

    for table, fields, first_id in (("areas", "label, color", 0), ("waves", "title", 1)):
        rows = connection.execute(f"SELECT id, {fields} FROM {table} ORDER BY id").fetchall()
        if not rows or any(
            row[0] != expected or any(not isinstance(value, str) or not value.strip() for value in row[1:])
            for expected, row in enumerate(rows, first_id)
        ):
            raise PlanError(f"The SQL snapshot contains invalid {table}.")
    rows = connection.execute("SELECT id, title, criteria, notes FROM tasks").fetchall()
    if not rows:
        raise PlanError("The SQL snapshot contains no tasks.")
    for task_id, title, criteria, notes in rows:
        if not isinstance(task_id, str) or not task_id.strip():
            raise PlanError("The SQL snapshot contains an invalid task ID.")
        _validate_fields({"title": title, "criteria": criteria, "notes": notes})


def _validate_fields(fields):
    if not isinstance(fields, dict) or not fields or fields.keys() - {*EDIT_FIELDS, "scope"}:
        raise PlanError("Supply at least one editable task field.")
    for key, value in fields.items():
        if key == "complete":
            if type(value) is not bool:
                raise PlanError("Completion must be true or false.")
        elif key == "scope":
            if value not in ("S", "M", "L"):
                raise PlanError("Effort must be S, M, or L.")
        elif (
            not isinstance(value, str)
            or len(value) > TEXT_LIMIT
            or "\0" in value
            or any("\ud800" <= char <= "\udfff" for char in value)
            or (key != "notes" and not value.strip())
        ):
            raise PlanError(f"Invalid task {key}.")


def _load(path, connection):
    try:
        content = path.read_bytes()
        connection.executescript(content.decode("utf-8"))
        connection.execute("PRAGMA foreign_keys = ON")
        _validate_rows(connection)
    except (OSError, UnicodeError, sqlite3.Error) as error:
        raise PlanError("Could not load a valid project SQL snapshot.") from error
    return hashlib.sha256(content).hexdigest()


def _read(connection, revision):
    areas = connection.execute("SELECT label, color FROM areas ORDER BY id").fetchall()
    waves = [row[0] for row in connection.execute("SELECT title FROM waves ORDER BY id")]
    tasks = {}
    for row in connection.execute("""
        SELECT id, wave, area, scope, title, criteria, notes, complete
        FROM tasks ORDER BY position
    """):
        task = dict(zip(("id", "wave", "area", "scope", *EDIT_FIELDS), row))
        task["complete"] = bool(task["complete"])
        task["requires"] = []
        tasks[task["id"]] = task
    for task, prerequisite in connection.execute(
        "SELECT task, prerequisite FROM prerequisites ORDER BY position"
    ):
        tasks[task]["requires"].append(prerequisite)
    return {"revision": revision, "areas": areas, "waves": waves, "tasks": list(tasks.values())}


def read_plan(path):
    with closing(sqlite3.connect(":memory:")) as connection:
        revision = _load(path, connection)
        return _read(connection, revision)


def _replace_snapshot(path, content):
    descriptor, staged = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(descriptor, "wb") as output:
            os.fchmod(output.fileno(), path.stat().st_mode & 0o777)
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        os.replace(staged, path)
    finally:
        if os.path.exists(staged):
            os.unlink(staged)


def update_plan(path, revision, updates):
    """Apply a batch of task updates if the supplied snapshot revision is current."""
    if not isinstance(revision, str) or not isinstance(updates, dict) or not updates:
        raise PlanError("Supply a plan revision and at least one task update.")
    for fields in updates.values():
        _validate_fields(fields)

    lock_path = Path(f"{path}.lock")
    with lock_path.open("a") as lock, closing(sqlite3.connect(":memory:")) as connection:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current_revision = _load(path, connection)
        if revision != current_revision:
            raise StalePlan("The saved plan changed. Reload it before saving again.")

        with connection:
            for task_id, fields in updates.items():
                # Keys are limited to editable fields by validation.
                assignments = ", ".join(f"{field} = ?" for field in fields)
                updated = connection.execute(
                    f"UPDATE tasks SET {assignments} WHERE id = ?",
                    (*fields.values(), task_id),
                )
                if not updated.rowcount:
                    raise PlanError(f"Unknown task ID: {task_id}.")
        content = dump(connection)
        next_revision = hashlib.sha256(content).hexdigest()
        if next_revision != current_revision:
            _replace_snapshot(path, content)
        return _read(connection, next_revision)
