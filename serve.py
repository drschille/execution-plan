"""Serve the execution graph and project-local plan API over loopback."""

import argparse
from functools import partial
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from threading import Condition, Thread

from dependency_plan import PlanError, StalePlan, read_plan, update_plan
from repository_plan import PLAN_FILE, load_config, load_repository, project_path, save_repository, unique_object


ASSET_DIR = Path(__file__).resolve().parent
PROJECT_INFO = "execution-plan.json"
PLAN_URL = "/api/plan"
EVENTS_URL = "/api/plan/events"
BOARD_ASSETS = {
    "dependency-graph.html": "text/html",
    "dependency-graph.css": "text/css",
    "dependency-graph.js": "text/javascript",
}
FILES = {
    **{f"/{name}": (name, kind) for name, kind in BOARD_ASSETS.items()},
    "/": ("dependency-graph.html", BOARD_ASSETS["dependency-graph.html"]),
    "/PROJECT-OVERVIEW.md": ("PROJECT-OVERVIEW.md", "text/plain"),
}
DEFAULT_PROJECT = {"name": "Execution plan", "title": "Execution plan", "workspace": "", "description": ""}
MAX_BODY = 4 * 1024 * 1024


class PlanWatcher:
    """Validate changes once per service and share the latest observation."""

    def __init__(self, read, snapshot=None):
        self.read = read
        self.snapshot = snapshot
        self.changed = Condition()
        self.sequence = 0
        self.observation = None
        self.closed = False
        self.thread = Thread(target=self.watch, daemon=True)
        self.thread.start()

    def watch(self):
        previous = None
        while True:
            with self.changed:
                if self.closed:
                    return
            try:
                info = self.snapshot.stat() if self.snapshot is not None else None
                signature = None if info is None else (
                    info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns
                )
            except OSError:
                signature = ()
            if signature is None or signature != previous:
                previous = signature
                try:
                    observation = ("revision", self.read()["revision"])
                except PlanError:
                    observation = ("unavailable", "The saved plan is temporarily unreadable.")
                with self.changed:
                    if observation != self.observation:
                        self.sequence += 1
                        self.observation = observation
                        self.changed.notify_all()
            with self.changed:
                self.changed.wait_for(lambda: self.closed, timeout=0.25)

    def next(self, sequence):
        with self.changed:
            self.changed.wait_for(lambda: self.closed or self.sequence != sequence, timeout=2)
            if self.closed:
                return None, None
            return self.sequence, self.observation if self.sequence != sequence else None

    def close(self):
        with self.changed:
            self.closed = True
            self.changed.notify_all()
        self.thread.join()


def project_info(root, repository=False):
    if repository:
        fields = load_repository(root)[0]['project']
        return {**DEFAULT_PROJECT, **fields, 'overview': (root / 'PROJECT-OVERVIEW.md').is_file()}
    path = root / PROJECT_INFO
    try:
        fields = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    except FileNotFoundError:
        fields = {}
    except (ValueError, OSError, RecursionError) as error:
        raise PlanError("Could not read project metadata.") from error
    if not isinstance(fields, dict) or fields.keys() - DEFAULT_PROJECT.keys() or any(
        not isinstance(value, str) for value in fields.values()
    ):
        raise PlanError("Invalid project metadata.")
    return {**DEFAULT_PROJECT, **fields, "overview": (root / "PROJECT-OVERVIEW.md").is_file()}


class GraphHandler(BaseHTTPRequestHandler):
    def __init__(self, *args, root, **kwargs):
        self.root = root
        super().__init__(*args, **kwargs)

    @property
    def expected_host(self):
        return f"127.0.0.1:{self.server.server_port}"

    @property
    def snapshot(self):
        return self.root / "dependency-graph.sql"

    def respond(self, status, content_type, payload):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)

    def json_response(self, status, value):
        self.respond(status, "application/json", json.dumps(value).encode("utf-8"))

    def error(self, status, message):
        self.json_response(status, {"error": message})

    def valid_host(self):
        if self.headers.get_all("Host") == [self.expected_host]:
            return True
        self.error(403, "Use the loopback address printed by the launcher.")
        return False

    def board_asset(self, filename, content_type):
        override = {"text/html": "layout", "text/css": "stylesheet"}.get(content_type)
        if self.server.repository and override:
            settings, _ = load_config(self.root)
            if override in settings:
                return project_path(self.root, settings[override])
        local = project_path(self.root, filename)
        return local if local.is_file() else ASSET_DIR / filename

    def do_GET(self):
        if not self.valid_host():
            return
        if self.path == EVENTS_URL:
            self.stream_plan()
            return
        try:
            if self.path == "/api/setup":
                self.json_response(200, {"ready": self.server.ready()})
            elif self.path in ("/", "/dependency-graph.html") and self.server.waiting and not self.server.ready():
                page = (ASSET_DIR / "setup.html").read_text(encoding="utf-8")
                page = page.replace("{{setup_url}}", f"http://{self.expected_host}/")
                page = page.replace("{{project_directory}}", escape(str(self.root)))
                self.respond(200, "text/html", page.encode())
            elif self.path == PLAN_URL:
                self.json_response(200, self.server.read())
            elif self.path == "/api/project":
                self.json_response(200, project_info(self.root, self.server.repository))
            elif self.path in FILES:
                filename, content_type = FILES[self.path]
                path = (self.board_asset(filename, content_type) if filename in BOARD_ASSETS
                        else self.root / filename)
                if path.is_file():
                    self.respond(200, content_type, path.read_bytes())
                else:
                    self.error(404, "This route is unavailable.")
            else:
                self.error(404, "This route is unavailable.")
        except (OSError, PlanError) as error:
            self.log_error("%s", error)
            self.error(500, "Could not load the project plan. Check the launcher output.")

    def stream_plan(self):
        self.close_connection = True
        self.connection.settimeout(5)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        try:
            self.end_headers()
            sequence = 0
            self.wfile.write(b"retry: 750\n\n")
            while True:
                sequence, observation = self.server.plan_watcher.next(sequence)
                if sequence is None:
                    return
                if observation:
                    event, value = observation
                    payload = f"event: {event}\ndata: {json.dumps(value)}\n\n".encode("utf-8")
                else:
                    payload = b": heartbeat\n\n"
                self.wfile.write(payload)
                self.wfile.flush()
        except OSError:
            return

    def do_POST(self):
        if not self.valid_host():
            return
        if self.path != PLAN_URL:
            self.error(404, "This route is unavailable.")
            return
        if self.headers.get_all("Origin") != [f"http://{self.expected_host}"]:
            self.error(403, "Open the local graph to save changes.")
            return
        if self.headers.get_content_type() != "application/json":
            self.error(415, "Send changes as JSON.")
            return
        lengths = self.headers.get_all("Content-Length") or []
        try:
            size = int(lengths[0]) if len(lengths) == 1 else 0
        except ValueError:
            size = 0
        if size <= 0:
            self.error(400, "A JSON request body is required.")
            return
        if size > MAX_BODY:
            self.error(413, "This update is too large.")
            return
        try:
            request = json.loads(self.rfile.read(size).decode("utf-8"), object_pairs_hook=unique_object)
        except (ValueError, RecursionError):
            self.error(400, "The request body is not valid JSON.")
            return
        try:
            if self.server.repository:
                if not isinstance(request, dict) or request.keys() != {"revision", "task_id", "base", "changes"}:
                    raise PlanError("Supply a revision, task ID, base values, and changed values.")
                plan = save_repository(
                    self.root, request["revision"], request["task_id"], request["base"], request["changes"]
                )
            else:
                if not isinstance(request, dict) or request.keys() != {"revision", "updates"}:
                    raise PlanError("Supply a plan revision and task updates.")
                plan = update_plan(self.snapshot, request["revision"], request["updates"])
            self.json_response(200, plan)
        except StalePlan as error:
            self.error(409, str(error))
        except PlanError as error:
            self.error(400, str(error))
        except (OSError, sqlite3.Error) as error:
            self.log_error("%s", error)
            self.error(500, "Could not save the project plan. Check the launcher output.")


class GraphServer(ThreadingHTTPServer):
    def __init__(self, root, port):
        super().__init__(("127.0.0.1", port), partial(GraphHandler, root=root))
        self.root = root
        self.snapshot = root / "dependency-graph.sql"
        self.repository_at_start = self.has_repository()
        self.waiting = not (self.repository_at_start or self.snapshot.exists())
        self.plan_watcher = PlanWatcher(
            self.read, None if self.repository_at_start or self.waiting else self.snapshot
        )

    def has_repository(self):
        path = self.root / PLAN_FILE
        return path.exists() or path.is_symlink()

    @property
    def repository(self):
        return self.repository_at_start or (self.waiting and self.has_repository())

    def read(self):
        if self.repository:
            return load_repository(self.root)[1]
        return read_plan(self.snapshot)

    def ready(self):
        try:
            self.read()
        except PlanError:
            return False
        return True

    def server_close(self):
        if hasattr(self, "plan_watcher"):
            self.plan_watcher.close()
        super().server_close()


def graph_server(root, port):
    return GraphServer(root, port)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765, help="loopback port (default: 8765)")
    parser.add_argument("--project-dir", type=Path, default=Path.cwd(),
                        help="directory containing a repository plan or SQL snapshot")
    args = parser.parse_args()
    with graph_server(args.project_dir.resolve(), args.port) as server:
        print(f"Open http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
