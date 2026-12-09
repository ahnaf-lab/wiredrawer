import os
import unittest

from wiredrawer.poller import Connection, parse_proc_net, read_connections

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


def _read_fixture(name: str) -> str:
    with open(os.path.join(FIXTURES_DIR, name), encoding="ascii") as handle:
        return handle.read()


class ParseProcNetTcpTest(unittest.TestCase):
    def setUp(self):
        self.connections = parse_proc_net(_read_fixture("tcp"), "tcp")

    def test_parses_one_connection_per_data_row(self):
        self.assertEqual(len(self.connections), 4)
        self.assertTrue(all(isinstance(c, Connection) for c in self.connections))

    def test_decodes_little_endian_ipv4_address_and_port(self):
        listening = self.connections[0]
        self.assertEqual(listening.local_addr, "127.0.0.54")
        self.assertEqual(listening.local_port, 53)
        self.assertEqual(listening.state, "LISTEN")

    def test_decodes_established_connection_with_remote_peer(self):
        established = self.connections[2]
        self.assertEqual(established.local_addr, "127.1.1.1")
        self.assertEqual(established.local_port, 8080)
        self.assertEqual(established.remote_addr, "127.1.1.2")
        self.assertEqual(established.remote_port, 40403)
        self.assertEqual(established.state, "ESTABLISHED")
        self.assertEqual(established.uid, 1000)
        self.assertEqual(established.inode, 55921)
        self.assertEqual(established.tx_queue, 18)

    def test_decodes_time_wait_connection(self):
        time_wait = self.connections[1]
        self.assertEqual(time_wait.local_addr, "127.0.0.1")
        self.assertEqual(time_wait.local_port, 45929)
        self.assertEqual(time_wait.remote_port, 55090)
        self.assertEqual(time_wait.state, "TIME_WAIT")

    def test_protocol_is_tagged_tcp(self):
        self.assertTrue(all(c.protocol == "tcp" for c in self.connections))


class ParseProcNetTcp6Test(unittest.TestCase):
    def setUp(self):
        self.connections = parse_proc_net(_read_fixture("tcp6"), "tcp6")

    def test_parses_one_connection_per_data_row(self):
        self.assertEqual(len(self.connections), 3)

    def test_decodes_unspecified_listening_address(self):
        listening = self.connections[0]
        self.assertEqual(listening.local_addr, "::")
        self.assertEqual(listening.local_port, 22)
        self.assertEqual(listening.state, "LISTEN")

    def test_decodes_ipv4_mapped_ipv6_address(self):
        mapped = self.connections[1]
        self.assertEqual(mapped.local_addr, "::ffff:10.1.0.140")
        self.assertEqual(mapped.local_port, 46112)
        self.assertEqual(mapped.remote_addr, "::ffff:20.85.130.105")
        self.assertEqual(mapped.remote_port, 443)
        self.assertEqual(mapped.state, "ESTABLISHED")

    def test_decodes_loopback_address(self):
        loopback = self.connections[2]
        self.assertEqual(loopback.local_addr, "::1")
        self.assertEqual(loopback.local_port, 1234)
        self.assertEqual(loopback.remote_addr, "::1")
        self.assertEqual(loopback.remote_port, 5678)
        self.assertEqual(loopback.state, "CLOSE_WAIT")

    def test_protocol_is_tagged_tcp6(self):
        self.assertTrue(all(c.protocol == "tcp6" for c in self.connections))


class ParseProcNetEdgeCasesTest(unittest.TestCase):
    def test_header_only_input_returns_empty_list(self):
        header = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
        self.assertEqual(parse_proc_net(header, "tcp"), [])

    def test_rejects_unknown_protocol(self):
        with self.assertRaises(ValueError):
            parse_proc_net("", "udp")

    def test_is_pure_and_deterministic(self):
        text = _read_fixture("tcp")
        first = parse_proc_net(text, "tcp")
        second = parse_proc_net(text, "tcp")
        self.assertEqual(first, second)


class ReadConnectionsTest(unittest.TestCase):
    def test_missing_files_yield_empty_list_without_raising(self):
        result = read_connections(
            tcp_path="/nonexistent/path/tcp",
            tcp6_path="/nonexistent/path/tcp6",
        )
        self.assertEqual(result, [])

    def test_reads_and_combines_both_fixture_files(self):
        result = read_connections(
            tcp_path=os.path.join(FIXTURES_DIR, "tcp"),
            tcp6_path=os.path.join(FIXTURES_DIR, "tcp6"),
        )
        self.assertEqual(len(result), 7)
        self.assertEqual(sum(1 for c in result if c.protocol == "tcp"), 4)
        self.assertEqual(sum(1 for c in result if c.protocol == "tcp6"), 3)


if __name__ == "__main__":
    unittest.main()
