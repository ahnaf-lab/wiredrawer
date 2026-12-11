"""Golden tests: a fixed connection-list fixture must map to an exact,
byte-for-byte station layout and train-schedule JSON.

Unlike test_layout.py and test_server.py, which check properties of the
output (counts, determinism, which ids appear), these tests pin the
*entire* JSON document against a checked-in golden file. Any change to
the layout math, the JSON shape, or the station/edge ordering that
alters so much as one coordinate will fail here even if every other
test still passes - that is the point of a golden test.
"""

from __future__ import annotations

import json
import os
import threading
import unittest
import urllib.request

from wiredrawer.layout import build_layout
from wiredrawer.poller import parse_proc_net, read_connections
from wiredrawer.server import ThreadingHTTPServer, layout_to_json, make_handler

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures", "golden")
TCP_FIXTURE = os.path.join(FIXTURES_DIR, "tcp")
TCP6_FIXTURE = os.path.join(FIXTURES_DIR, "tcp6")
GOLDEN_JSON = os.path.join(FIXTURES_DIR, "layout.json")


def _load_golden() -> dict:
    with open(GOLDEN_JSON, encoding="utf-8") as handle:
        return json.load(handle)


def _golden_connections():
    with open(TCP_FIXTURE, encoding="ascii") as handle:
        tcp_text = handle.read()
    with open(TCP6_FIXTURE, encoding="ascii") as handle:
        tcp6_text = handle.read()
    return parse_proc_net(tcp_text, "tcp") + parse_proc_net(tcp6_text, "tcp6")


class GoldenLayoutTest(unittest.TestCase):
    """The fixed fixture, run straight through the layout pipeline, must
    reproduce the checked-in golden document exactly."""

    def setUp(self):
        self.golden = _load_golden()
        layout = build_layout(_golden_connections())
        self.actual = layout_to_json(layout)

    def test_matches_golden_document_exactly(self):
        self.assertEqual(self.actual, self.golden)

    def test_station_ids_appear_in_the_golden_order(self):
        expected_ids = [s["id"] for s in self.golden["stations"]]
        actual_ids = [s["id"] for s in self.actual["stations"]]
        self.assertEqual(actual_ids, expected_ids)

    def test_a_remote_with_two_sockets_schedules_two_parallel_trains(self):
        trains_to_same_remote = [
            edge for edge in self.actual["edges"] if edge["target"] == "93.184.216.34:443"
        ]
        self.assertEqual(len(trains_to_same_remote), 2)
        self.assertEqual(
            sorted(edge["local_port"] for edge in trains_to_same_remote),
            [51000, 51001],
        )

    def test_listening_socket_schedules_a_train_to_the_unspecified_remote(self):
        listen_edge = next(
            edge for edge in self.actual["edges"] if edge["target"] == "0.0.0.0:0"
        )
        self.assertEqual(listen_edge["state"], "LISTEN")
        self.assertEqual(listen_edge["local_port"], 8765)

    def test_read_connections_against_the_fixture_paths_matches_golden(self):
        connections = read_connections(tcp_path=TCP_FIXTURE, tcp6_path=TCP6_FIXTURE)
        layout = build_layout(connections)
        self.assertEqual(layout_to_json(layout), self.golden)


class GoldenServerTest(unittest.TestCase):
    """The same fixed fixture, served over real HTTP, must produce the
    identical golden document the client's JavaScript will render."""

    def setUp(self):
        self.golden = _load_golden()
        handler = make_handler(
            lambda: read_connections(tcp_path=TCP_FIXTURE, tcp6_path=TCP6_FIXTURE)
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def test_api_layout_response_matches_golden_document_exactly(self):
        url = f"http://127.0.0.1:{self.server.server_port}/api/layout"
        with urllib.request.urlopen(url, timeout=5) as response:
            body = response.read()
        self.assertEqual(json.loads(body), self.golden)


if __name__ == "__main__":
    unittest.main()
