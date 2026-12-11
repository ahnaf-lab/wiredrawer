import json
import threading
import unittest
import urllib.request
from unittest import mock

from wiredrawer import cli
from wiredrawer.demo import demo_connections
from wiredrawer.layout import build_layout
from wiredrawer.server import layout_to_json


class ProcPathsTest(unittest.TestCase):
    def test_default_paths_point_at_proc_net(self):
        tcp_path, tcp6_path = cli._paths_for_pid(None)
        self.assertEqual(tcp_path, "/proc/net/tcp")
        self.assertEqual(tcp6_path, "/proc/net/tcp6")

    def test_pid_paths_point_at_that_process_namespace(self):
        tcp_path, tcp6_path = cli._paths_for_pid(1234)
        self.assertEqual(tcp_path, "/proc/1234/net/tcp")
        self.assertEqual(tcp6_path, "/proc/1234/net/tcp6")


class DemoConnectionsTest(unittest.TestCase):
    def test_demo_connections_is_non_empty_and_all_tcp(self):
        connections = demo_connections()
        self.assertGreater(len(connections), 0)
        self.assertTrue(all(c.protocol == "tcp" for c in connections))

    def test_demo_connections_includes_a_listening_socket(self):
        connections = demo_connections()
        self.assertTrue(any(c.state == "LISTEN" for c in connections))


class ResolveConnectionSourceTest(unittest.TestCase):
    def test_force_demo_returns_the_demo_connection_list(self):
        source, description = cli.resolve_connection_source(force_demo=True)
        self.assertEqual(source(), demo_connections())
        self.assertIn("demo", description)

    def test_without_force_demo_uses_proc_when_available(self):
        if not cli._proc_available():
            self.skipTest("/proc not available on this platform")
        source, description = cli.resolve_connection_source(pid=None, force_demo=False)
        self.assertEqual(description, "this host")
        self.assertIsNot(source, demo_connections)

    def test_pid_is_reflected_in_the_description(self):
        if not cli._proc_available():
            self.skipTest("/proc not available on this platform")
        _, description = cli.resolve_connection_source(pid=4321, force_demo=False)
        self.assertEqual(description, "pid 4321")


class BuildServerTest(unittest.TestCase):
    def test_serves_layout_matching_the_given_connection_source(self):
        server = cli.build_server("127.0.0.1", 0, demo_connections)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/api/layout"
            with urllib.request.urlopen(url, timeout=5) as response:
                body = response.read()
            expected = layout_to_json(build_layout(demo_connections()))
            self.assertEqual(json.loads(body), expected)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


class MainArgParsingTest(unittest.TestCase):
    def test_watch_with_pid_calls_watch_with_parsed_arguments(self):
        with mock.patch.object(cli, "watch") as mock_watch:
            cli.main(["watch", "4321", "--host", "0.0.0.0", "--port", "9999"])
        mock_watch.assert_called_once_with(
            pid=4321, host="0.0.0.0", port=9999, force_demo=False
        )

    def test_watch_without_pid_defaults_to_none(self):
        with mock.patch.object(cli, "watch") as mock_watch:
            cli.main(["watch", "--demo"])
        mock_watch.assert_called_once_with(
            pid=None, host=cli.DEFAULT_HOST, port=cli.DEFAULT_PORT, force_demo=True
        )

    def test_non_positive_pid_is_rejected(self):
        with self.assertRaises(SystemExit):
            cli.main(["watch", "0"])

    def test_missing_command_is_rejected(self):
        with self.assertRaises(SystemExit):
            cli.main([])


if __name__ == "__main__":
    unittest.main()
