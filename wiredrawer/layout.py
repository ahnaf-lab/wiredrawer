"""Build a deterministic station-graph layout from a connection list.

The subway map has exactly one "host" station (your machine) at the
center, plus one "remote" station per distinct (remote address, remote
port) pair. Lines (edges) run from the host to each remote station, one
per connection, so a remote peer with several open connections gets
several parallel trains on the same line.

Station positions are derived only from the sorted set of remote
station ids, never from poll order or dict/set iteration order, so the
same connections always produce the same layout no matter what order
the poller returned them in.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .poller import Connection

HOST_STATION_ID = "host"


@dataclass(frozen=True)
class Station:
    id: str
    label: str
    kind: str  # "host" or "remote"
    x: float
    y: float


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    connection: Connection


@dataclass(frozen=True)
class Layout:
    stations: list[Station]
    edges: list[Edge]


def _remote_station_id(addr: str, port: int) -> str:
    return f"{addr}:{port}"


def build_layout(connections: list[Connection], radius: float = 1.0) -> Layout:
    """Lay out `connections` as a host station ringed by remote stations.

    `radius` controls the distance of remote stations from the host and
    is purely cosmetic; it does not affect which stations or edges are
    produced.
    """
    remote_ids = sorted(
        {_remote_station_id(c.remote_addr, c.remote_port) for c in connections}
    )

    stations = [Station(id=HOST_STATION_ID, label="host", kind="host", x=0.0, y=0.0)]
    total = len(remote_ids)
    for index, remote_id in enumerate(remote_ids):
        angle = (2 * math.pi * index) / total
        stations.append(
            Station(
                id=remote_id,
                label=remote_id,
                kind="remote",
                x=radius * math.cos(angle),
                y=radius * math.sin(angle),
            )
        )

    ordered_connections = sorted(
        connections,
        key=lambda c: (c.remote_addr, c.remote_port, c.local_addr, c.local_port),
    )
    edges = [
        Edge(
            source=HOST_STATION_ID,
            target=_remote_station_id(c.remote_addr, c.remote_port),
            connection=c,
        )
        for c in ordered_connections
    ]

    return Layout(stations=stations, edges=edges)
