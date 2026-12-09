import math
import unittest

from wiredrawer.layout import HOST_STATION_ID, build_layout
from wiredrawer.poller import Connection


def _connection(remote_addr, remote_port, local_port=12345, state="ESTABLISHED"):
    return Connection(
        protocol="tcp",
        local_addr="10.0.0.5",
        local_port=local_port,
        remote_addr=remote_addr,
        remote_port=remote_port,
        state=state,
        uid=1000,
        inode=1,
        tx_queue=0,
        rx_queue=0,
    )


class BuildLayoutTest(unittest.TestCase):
    def test_empty_connections_yield_only_host_station(self):
        layout = build_layout([])
        self.assertEqual(len(layout.stations), 1)
        self.assertEqual(layout.stations[0].id, HOST_STATION_ID)
        self.assertEqual(layout.stations[0].kind, "host")
        self.assertEqual(layout.edges, [])

    def test_one_station_per_distinct_remote_endpoint(self):
        connections = [
            _connection("93.184.216.34", 443),
            _connection("93.184.216.34", 443, local_port=54321),
            _connection("1.1.1.1", 53),
        ]
        layout = build_layout(connections)

        remote_stations = [s for s in layout.stations if s.kind == "remote"]
        self.assertEqual(len(remote_stations), 2)
        self.assertEqual(len(layout.edges), 3)

        remote_ids = {s.id for s in remote_stations}
        self.assertEqual(remote_ids, {"93.184.216.34:443", "1.1.1.1:53"})

    def test_host_station_sits_at_the_origin(self):
        layout = build_layout([_connection("1.1.1.1", 53)])
        host = next(s for s in layout.stations if s.id == HOST_STATION_ID)
        self.assertEqual((host.x, host.y), (0.0, 0.0))

    def test_remote_stations_are_evenly_spaced_on_the_radius(self):
        connections = [
            _connection("1.1.1.1", 53),
            _connection("2.2.2.2", 80),
            _connection("3.3.3.3", 443),
        ]
        layout = build_layout(connections, radius=2.0)
        remote_stations = [s for s in layout.stations if s.kind == "remote"]

        for station in remote_stations:
            distance = math.hypot(station.x, station.y)
            self.assertAlmostEqual(distance, 2.0)

        # Distinct stations must not be placed on top of each other.
        positions = {(round(s.x, 6), round(s.y, 6)) for s in remote_stations}
        self.assertEqual(len(positions), len(remote_stations))

    def test_layout_is_deterministic_regardless_of_input_order(self):
        connections = [
            _connection("1.1.1.1", 53),
            _connection("2.2.2.2", 80),
            _connection("3.3.3.3", 443),
        ]
        reversed_connections = list(reversed(connections))

        first = build_layout(connections)
        second = build_layout(reversed_connections)

        self.assertEqual(first.stations, second.stations)
        self.assertEqual(
            [(e.source, e.target) for e in first.edges],
            [(e.source, e.target) for e in second.edges],
        )

    def test_edges_connect_host_to_the_matching_remote_station(self):
        layout = build_layout([_connection("1.1.1.1", 53)])
        edge = layout.edges[0]
        self.assertEqual(edge.source, HOST_STATION_ID)
        self.assertEqual(edge.target, "1.1.1.1:53")
        self.assertEqual(edge.connection.remote_addr, "1.1.1.1")

    def test_ipv6_addresses_with_embedded_colons_are_handled(self):
        connections = [_connection("::1", 5678, state="CLOSE_WAIT")]
        layout = build_layout(connections)
        remote_station = next(s for s in layout.stations if s.kind == "remote")
        self.assertEqual(remote_station.id, "::1:5678")
        self.assertEqual(layout.edges[0].target, "::1:5678")


if __name__ == "__main__":
    unittest.main()
