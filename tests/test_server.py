import json
import threading
import unittest
import urllib.error
import urllib.request

from wiredrawer.poller import Connection
from wiredrawer.server import ThreadingHTTPServer, make_handler


def _connection(remote_addr, remote_port):
    return Connection(
        protocol="tcp",
        local_addr="10.0.0.5",
        local_port=12345,
        remote_addr=remote_addr,
        remote_port=remote_port,
        state="ESTABLISHED",
        uid=1000,
        inode=1,
        tx_queue=0,
        rx_queue=0,
    )


class ServerTestCase(unittest.TestCase):
    """Base class that spins up a real server bound to a fixed connection list."""

    connections = [_connection("93.184.216.34", 443), _connection("1.1.1.1", 53)]

    def setUp(self):
        handler = make_handler(lambda: self.connections)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def get(self, path):
        with urllib.request.urlopen(f"{self.base_url}{path}", timeout=5) as response:
            return response.status, response.getheader("Content-Type"), response.read()


class LayoutEndpointTest(ServerTestCase):
    def test_returns_json_with_expected_stations_and_edges(self):
        status, content_type, body = self.get("/api/layout")
        self.assertEqual(status, 200)
        self.assertIn("application/json", content_type)

        data = json.loads(body)
        self.assertEqual(len(data["edges"]), 2)

        remote_ids = {s["id"] for s in data["stations"] if s["kind"] == "remote"}
        self.assertEqual(remote_ids, {"93.184.216.34:443", "1.1.1.1:53"})

        host_station = next(s for s in data["stations"] if s["kind"] == "host")
        self.assertEqual(host_station["x"], 0.0)
        self.assertEqual(host_station["y"], 0.0)

    def test_edge_fields_reflect_the_underlying_connection(self):
        _, _, body = self.get("/api/layout")
        data = json.loads(body)
        edge = next(e for e in data["edges"] if e["target"] == "1.1.1.1:53")
        self.assertEqual(edge["protocol"], "tcp")
        self.assertEqual(edge["remote_port"], 53)
        self.assertEqual(edge["state"], "ESTABLISHED")

    def test_reflects_the_live_connection_source_on_every_call(self):
        status_before, _, body_before = self.get("/api/layout")
        self.assertEqual(len(json.loads(body_before)["edges"]), 2)

        self.connections = [_connection("8.8.8.8", 53)]

        _, _, body_after = self.get("/api/layout")
        data_after = json.loads(body_after)
        self.assertEqual(len(data_after["edges"]), 1)
        self.assertEqual(data_after["edges"][0]["target"], "8.8.8.8:53")


class StaticFileTest(ServerTestCase):
    def test_root_serves_html(self):
        status, content_type, body = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", content_type)
        self.assertIn(b"<svg", body)

    def test_serves_javascript_that_polls_the_layout_endpoint(self):
        status, content_type, body = self.get("/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", content_type)
        self.assertIn(b"/api/layout", body)

    def test_serves_stylesheet(self):
        status, content_type, body = self.get("/style.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", content_type)
        self.assertGreater(len(body), 0)

    def test_unknown_path_returns_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/does-not-exist")
        self.assertEqual(ctx.exception.code, 404)

    def test_path_traversal_attempt_is_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/../pyproject.toml")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
