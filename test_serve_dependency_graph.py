"""Loopback HTTP contract tests for the Pilot execution graph."""

from http.client import HTTPConnection
import json
from pathlib import Path
import socket
import tempfile
from threading import Event, Thread
import unittest
from unittest.mock import patch

from initialize import initialize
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
            if response.getheader("Content-Type").startswith("application/json"):
                payload = json.loads(payload)
            return response.status, payload
        finally:
            connection.close()

    def test_routes(self):
        for route in FILES:
            self.assertEqual(self.request("GET", route)[0], 200)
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


if __name__ == "__main__":
    unittest.main()
