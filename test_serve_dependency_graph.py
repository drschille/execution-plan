"""Loopback HTTP contract tests for the Pilot execution graph."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
from pathlib import Path
import socket
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import patch

from initialize import initialize, initialize_repository
from serve import EVENTS_URL, FILES, PLAN_URL, GraphHandler, graph_server


class GraphApiTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.snapshot = root / "dependency-graph.sql"
        initialize(Path(__file__).parent / "examples/community-garden.json", root)
        (root / "PROJECT-OVERVIEW.md").write_text("# Sample overview", encoding="utf-8")
        server = graph_server(root, 0)
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.port = server.server_port
        self.origin = f"http://127.0.0.1:{self.port}"

    def request(self, method, path, body=None, headers=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            payload = response.read()
            if response.getheader("Content-Type", "").startswith("application/json"):
                payload = json.loads(payload)
            return response.status, payload
        finally:
            connection.close()

    def test_routes(self):
        for route in FILES:
            self.assertEqual(self.request("GET", route)[0], 200)
        html = self.request("GET", "/")[1]
        self.assertIn(b"Phosphor Icons Regular", html)
        self.assertIn(b'href="dependency-graph.css"', html)
        self.assertIn(b'src="dependency-graph.js"', html)
        self.assertEqual(self.request("GET", PLAN_URL)[0], 200)
        for route in ("/dependency-graph.sql", "/../dependency-graph.sql", "/.git/config"):
            status, payload = self.request("GET", route)
            self.assertEqual(status, 404)
            self.assertIn("error", payload)
        self.assertEqual(self.request("GET", PLAN_URL, headers={"Host": "outside.test"})[0], 403)

    def test_valid_writes_stale_writes_and_origin(self):
        _, plan = self.request("GET", PLAN_URL)
        complete = not next(task["complete"] for task in plan["tasks"] if task["id"] == "G1")
        data = json.dumps({"revision": plan["revision"], "updates": {"G1": {"complete": complete}}})
        json_headers = {"Content-Type": "application/json"}
        for origin in ({}, {"Origin": "null"}, {"Origin": "http://outside.test"}):
            status, payload = self.request("POST", PLAN_URL, data, {**json_headers, **origin})
            self.assertEqual(status, 403)
            self.assertIn("error", payload)
        self.assertEqual(self.request("GET", PLAN_URL), (200, plan))
        headers = {**json_headers, "Origin": self.origin}
        status, saved = self.request("POST", PLAN_URL, data, headers)
        self.assertEqual(status, 200)
        self.assertEqual(next(task["complete"] for task in saved["tasks"] if task["id"] == "G1"), complete)
        self.assertEqual(self.request("POST", PLAN_URL, data, headers)[0], 409)
        self.assertEqual(self.request("GET", PLAN_URL), (200, saved))

    def test_invalid_json_response(self):
        headers = {"Content-Type": "application/json", "Origin": self.origin}
        for invalid in ("{", "[]", '{"revision": "a", "revision": "b", "updates": {}}'):
            status, payload = self.request("POST", PLAN_URL, invalid, headers)
            self.assertEqual(status, 400)
            self.assertIn("error", payload)
        self.assertEqual(self.request("POST", PLAN_URL, "{}", {"Origin": self.origin})[0], 415)

    def test_stream_tracks_api_and_external_updates_and_recovers(self):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(connection.close)
        finished = Event()
        handle = GraphHandler.stream_plan

        def track_handler(handler):
            try:
                handle(handler)
            finally:
                finished.set()

        with patch.object(GraphHandler, "stream_plan", track_handler):
            connection.request("GET", EVENTS_URL)
            sock = connection.sock
            stream = connection.getresponse()
        self.addCleanup(stream.close)
        self.assertEqual(stream.getheader("Content-Type"), "text/event-stream; charset=utf-8")

        def event():
            while True:
                line = stream.readline().decode()
                self.assertTrue(line, "stream closed before the next event")
                if line.startswith("event: "):
                    value = json.loads(stream.readline().decode()[6:])
                    self.assertEqual(stream.readline(), b"\n")
                    return line.strip()[7:], value

        _, initial = self.request("GET", PLAN_URL)
        self.assertEqual(event(), ("revision", initial["revision"]))
        data = json.dumps({"revision": initial["revision"], "updates": {"G1": {"notes": "Stream test"}}})
        status, saved = self.request("POST", PLAN_URL, data, {
            "Content-Type": "application/json", "Origin": self.origin,
        })
        self.assertEqual(status, 200)
        self.assertEqual(event(), ("revision", saved["revision"]))
        valid = self.snapshot.read_text()
        staged = self.snapshot.with_suffix(".tmp")
        staged.write_text("invalid")
        staged.replace(self.snapshot)
        self.assertEqual(event()[0], "unavailable")
        staged.write_text(valid.replace("Stream test", "External replacement"))
        staged.replace(self.snapshot)
        _, external = self.request("GET", PLAN_URL)
        self.assertEqual(event(), ("revision", external["revision"]))
        sock.shutdown(socket.SHUT_RDWR)
        self.assertTrue(finished.wait(5), "disconnected stream handler stayed open")


class RepositoryApiTest(unittest.TestCase):
    request = GraphApiTest.request

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        initialize_repository(Path(__file__).parent / "examples/community-garden.json", self.root)
        self.start_server()

    def start_server(self):
        server = graph_server(self.root, 0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def stop():
            server.shutdown()
            thread.join()
            server.server_close()
        self.addCleanup(stop)
        self.port = server.server_port
        self.origin = f"http://127.0.0.1:{self.port}"

    def save(self, revision, task, base, changes):
        return self.request("POST", PLAN_URL, json.dumps({
            "revision": revision, "task_id": task, "base": base, "changes": changes,
        }), {"Origin": self.origin, "Content-Type": "application/json"})

    def test_repository_concurrent_updates_retry_and_conflict(self):
        _, plan = self.request("GET", PLAN_URL)
        revision = plan["revision"]
        with ThreadPoolExecutor(max_workers=2) as clients:
            requests = [
                clients.submit(self.save, revision, task, {"complete": False}, {"complete": True})
                for task in ("G1", "V1")
            ]
            self.assertEqual([request.result()[0] for request in requests], [200, 200])
        _, saved = self.request("GET", PLAN_URL)
        self.assertEqual({task["id"] for task in saved["tasks"] if task["complete"]}, {"G1", "V1"})
        self.assertEqual(self.save(revision, "G1", {"complete": False}, {"complete": True}), (200, saved))
        original = saved["tasks"][0]["criteria"]
        self.assertEqual(self.save(revision, "G1", {"criteria": original}, {"criteria": "First edit"})[0], 200)
        self.assertEqual(self.save(revision, "G1", {"criteria": original}, {"criteria": "Other edit"})[0], 409)
        self.assertEqual(self.request("GET", PLAN_URL)[1]["tasks"][0]["criteria"], "First edit")

    def test_repository_title_and_effort_edits_persist(self):
        _, plan = self.request("GET", PLAN_URL)
        task = plan["tasks"][0]
        base = {key: task[key] for key in ("title", "scope")}
        changes = {"title": "Survey and photograph the beds", "scope": "L"}
        markdown = self.root / "tasks" / f"{task['id']}.md"
        original_details = markdown.read_bytes()
        self.assertEqual(self.save(plan["revision"], task["id"], base, changes)[0], 200)
        self.assertEqual(self.save(plan["revision"], task["id"], base, {**changes, "scope": "M"})[0], 409)
        self.assertEqual(self.save(plan["revision"], task["id"], changes, {**changes, "scope": "XL"})[0], 400)
        _, updated = self.request("GET", PLAN_URL)
        self.assertEqual({key: updated["tasks"][0][key] for key in changes}, changes)
        self.assertEqual(markdown.read_bytes(), original_details)

    def test_repository_assets_and_agents(self):
        self.assertIn(b"Phosphor Icons Regular", self.request("GET", "/")[1])
        for name, custom in {
            "dependency-graph.html": b"<title>Local board</title>",
            "dependency-graph.css": b"body { color: red; }",
            "dependency-graph.js": b"// Local board script",
        }.items():
            local = self.root / name
            original = self.request("GET", f"/{name}")[1]
            local.write_bytes(custom)
            self.assertEqual(self.request("GET", f"/{name}"), (200, custom))
            if name.endswith(".html"):
                self.assertEqual(self.request("GET", "/"), (200, custom))
            if name.endswith(".js"):
                local.unlink()
                self.assertEqual(self.request("GET", f"/{name}"), (200, original))
                local.symlink_to(Path(__file__).resolve())
                self.assertEqual(self.request("GET", f"/{name}")[0], 500)
                local.unlink()
        (self.root / "custom.html").write_text("<title>Custom layout</title>")
        (self.root / "custom.css").write_text("body { color: blue; }")
        config = self.root / "plan-config.json"
        config.write_text(json.dumps({
            "layout": "custom.html", "stylesheet": "custom.css",
            "agents": {"areas": {"Garden preparation": "area-agent"}, "tasks": {"G1": "task-agent"}},
        }))
        self.assertEqual(self.request("GET", "/"), (200, b"<title>Custom layout</title>"))
        self.assertEqual(self.request("GET", "/dependency-graph.css"), (200, b"body { color: blue; }"))
        self.assertEqual(self.request("GET", "/dependency-graph.js")[0], 200)
        _, plan = self.request("GET", PLAN_URL)
        by_id = {task["id"]: task for task in plan["tasks"]}
        self.assertEqual(by_id["G1"]["agent"], "task-agent")
        self.assertEqual(by_id["G2"]["agent"], "area-agent")
        (self.root / "escape.css").symlink_to(Path(__file__).resolve())
        config.write_text(json.dumps({"stylesheet": "escape.css"}))
        status, error = self.request("GET", "/dependency-graph.css")
        self.assertEqual(status, 500)
        self.assertIn("error", error)

    def test_repository_plan_persists_after_restart_and_recovers(self):
        status, plan = self.request("GET", PLAN_URL)
        self.assertEqual(status, 200)
        self.assertEqual(plan["format"], "repository")
        self.assertEqual(self.request("GET", "/api/project")[1]["name"], "Community Garden")
        status, saved = self.save(plan["revision"], "G1", {"complete": False}, {"complete": True})
        self.assertEqual(status, 200)
        path = self.root / "tasks/G1.md"
        markdown = path.read_bytes()
        path.write_text("invalid")
        self.assertEqual(self.request("GET", PLAN_URL)[0], 500)
        path.write_bytes(markdown)
        self.assertEqual(self.request("GET", PLAN_URL), (200, saved))
        with graph_server(self.root, 0) as reopened:
            self.assertEqual(reopened.read()["revision"], saved["revision"])
            self.assertTrue(reopened.read()["tasks"][0]["complete"])

if __name__ == "__main__":
    unittest.main()


class SetupApiTest(unittest.TestCase):
    request = GraphApiTest.request

    def test_project_routes_each_plan_and_uses_shared_assets(self):
        example = Path(__file__).parent / "examples/community-garden.json"
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            collection = root / "plans"
            first = collection / "first"
            second = collection / "second plan"
            initialize_repository(example, first)
            shared_script = collection / "dependency-graph.js"
            shared_script.write_text("// Shared board script")
            self.assertFalse((first / shared_script.name).exists())
            with graph_server(root, 0) as server:
                self.port = server.server_port
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    self.assertEqual(self.request("GET", "/")[0], 302)
                    self.assertFalse(self.request("GET", "/plans/first/api/project")[1]["hasPlanPicker"])
                    initialize_repository(example, second)
                    self.assertFalse((second / shared_script.name).exists())
                    with self.subTest("picker links to both plans"):
                        status, page = self.request("GET", "/")
                        self.assertEqual(status, 200)
                        self.assertIn(b"Select a plan", page)
                        self.assertIn(b'href="/plans/first/"', page)
                        self.assertIn(b'href="/plans/second%20plan/"', page)
                        self.assertEqual(self.request("GET", "/plans/"), (200, page))
                        self.assertTrue(self.request("GET", "/plans/first/api/project")[1]["hasPlanPicker"])
                        self.assertIn(b'href="/plans/"', self.request("GET", "/plans/first/")[1])
                    for prefix in ("/plans/first", "/plans/second%20plan"):
                        self.assertEqual(self.request("GET", prefix)[0], 302)
                        self.assertIn(b"dependency-graph.js", self.request("GET", prefix + "/")[1])
                        self.assertEqual(
                            self.request("GET", prefix + "/dependency-graph.js"),
                            (200, b"// Shared board script"),
                        )
                    prefix = "/plans/first"
                    before = self.request("GET", prefix + PLAN_URL)[1]
                    headers = {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{self.port}"}
                    update = {
                        "revision": before["revision"], "task_id": "G1",
                        "base": {"complete": False}, "changes": {"complete": True},
                    }
                    status, saved = self.request("POST", prefix + PLAN_URL, json.dumps(update), headers)
                    self.assertEqual(status, 200)
                    self.assertTrue(next(task["complete"] for task in saved["tasks"] if task["id"] == "G1"))
                    self.assertEqual(self.request("GET", "/plans/second%20plan" + PLAN_URL), (200, before))
                    self.assertEqual(self.request("GET", "/plans/%2e%2e" + PLAN_URL)[0], 404)
                finally:
                    server.shutdown()
                    worker.join()

    def test_setup_transitions_to_plan_on_loopback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with graph_server(root, 0) as server:
                self.assertEqual(server.server_address[0], "127.0.0.1")
                self.port = server.server_port
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    setup = self.request("GET", "/")[1]
                    self.assertIn(b"Set up your plan", setup)
                    self.assertIn(f"http://127.0.0.1:{self.port}/".encode(), setup)
                    self.assertIn(str(root).encode(), setup)
                    self.assertIn(b"--no-serve", setup)
                    self.assertEqual(self.request("GET", "/api/setup"), (200, {"ready": False}))
                    initialize_repository(Path(__file__).parent / "examples/community-garden.json", root)
                    self.assertEqual(self.request("GET", "/api/setup"), (200, {"ready": True}))
                    self.assertIn(b"dependency-graph.js", self.request("GET", "/")[1])
                    self.assertEqual(self.request("GET", PLAN_URL)[1]["format"], "repository")
                finally:
                    server.shutdown()
                    worker.join()
