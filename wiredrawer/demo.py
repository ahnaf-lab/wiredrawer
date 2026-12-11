"""A synthetic connection list for platforms without /proc.

`wiredrawer watch` normally reads `/proc/net/tcp(6)`, which only exists on
Linux. Everywhere else (macOS, Windows, a container without /proc mounted)
there is nothing to poll, so the CLI falls back to this fixed set of
connections instead of just failing - the subway-map UI still has
something concrete to render and someone can see what the tool looks like
before trying it against a real Linux host.
"""

from __future__ import annotations

from .poller import Connection


def demo_connections() -> list[Connection]:
    """Return a small, fixed list of connections standing in for /proc.

    The list is rebuilt on every call (rather than shared as a module
    constant) so callers can freely treat it like any other connection
    source, including one that's polled repeatedly.
    """
    return [
        Connection(
            protocol="tcp",
            local_addr="10.0.0.5",
            local_port=51000,
            remote_addr="93.184.216.34",
            remote_port=443,
            state="ESTABLISHED",
            uid=1000,
            inode=101,
            tx_queue=0,
            rx_queue=0,
        ),
        Connection(
            protocol="tcp",
            local_addr="10.0.0.5",
            local_port=51001,
            remote_addr="1.1.1.1",
            remote_port=53,
            state="ESTABLISHED",
            uid=1000,
            inode=102,
            tx_queue=0,
            rx_queue=0,
        ),
        Connection(
            protocol="tcp",
            local_addr="10.0.0.5",
            local_port=44120,
            remote_addr="140.82.121.4",
            remote_port=443,
            state="TIME_WAIT",
            uid=1000,
            inode=103,
            tx_queue=0,
            rx_queue=0,
        ),
        Connection(
            protocol="tcp",
            local_addr="0.0.0.0",
            local_port=8765,
            remote_addr="0.0.0.0",
            remote_port=0,
            state="LISTEN",
            uid=1000,
            inode=104,
            tx_queue=0,
            rx_queue=0,
        ),
    ]
