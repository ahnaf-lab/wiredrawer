"""The `wiredrawer` command-line entry point.

`wiredrawer watch [pid]` starts the HTTP server from `wiredrawer.server`
against a connection source chosen like this:

- no pid given: this host's own view of the socket table,
  `/proc/net/tcp(6)`.
- a pid given: that process's network namespace, `/proc/<pid>/net/tcp(6)`
  (readable without root as long as the target process shares your user).
- `--demo`, or /proc missing outright (non-Linux platforms): a fixed,
  synthetic connection list from `wiredrawer.demo`, so the map always has
  something to draw.
"""

from __future__ import annotations

import argparse
import os
from http.server import ThreadingHTTPServer
from typing import Callable

from .demo import demo_connections
from .poller import Connection, read_connections
from .server import DEFAULT_HOST, DEFAULT_PORT, make_handler

PROC_ROOT = "/proc"


def _proc_available() -> bool:
    return os.path.isdir(PROC_ROOT)


def _paths_for_pid(pid: int | None) -> tuple[str, str]:
    """Return the (tcp, tcp6) /proc paths to poll for `pid`.

    `pid=None` means "this host", which on Linux is the same table every
    process sees under /proc/net/tcp(6) rather than a path naming a
    specific pid.
    """
    if pid is None:
        return "/proc/net/tcp", "/proc/net/tcp6"
    base = f"/proc/{pid}/net"
    return f"{base}/tcp", f"{base}/tcp6"


def resolve_connection_source(
    pid: int | None = None, force_demo: bool = False
) -> tuple[Callable[[], list[Connection]], str]:
    """Pick the connection source and a human-readable description of it."""
    if force_demo or not _proc_available():
        return demo_connections, "synthetic demo data"
    tcp_path, tcp6_path = _paths_for_pid(pid)
    description = f"pid {pid}" if pid is not None else "this host"
    source = lambda: read_connections(tcp_path=tcp_path, tcp6_path=tcp6_path)
    return source, description


def build_server(
    host: str, port: int, connection_source: Callable[[], list[Connection]]
) -> ThreadingHTTPServer:
    handler = make_handler(connection_source)
    return ThreadingHTTPServer((host, port), handler)


def watch(
    pid: int | None = None,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    force_demo: bool = False,
) -> None:
    connection_source, description = resolve_connection_source(pid, force_demo)
    server = build_server(host, port, connection_source)
    try:
        print(f"wiredrawer watching {description} on http://{host}:{server.server_port}")
        server.serve_forever()
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="wiredrawer",
        description="Render a process's live socket table as an animated subway map.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    watch_parser = subparsers.add_parser(
        "watch", help="serve the subway map for a process's socket table"
    )
    watch_parser.add_argument(
        "pid",
        type=int,
        nargs="?",
        default=None,
        help="process id to watch (default: this host's own connections)",
    )
    watch_parser.add_argument("--host", default=DEFAULT_HOST)
    watch_parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    watch_parser.add_argument(
        "--demo",
        action="store_true",
        help="use a fixed synthetic connection list instead of /proc",
    )

    args = parser.parse_args(argv)

    if args.pid is not None and args.pid <= 0:
        parser.error("pid must be a positive integer")

    watch(pid=args.pid, host=args.host, port=args.port, force_demo=args.demo)


if __name__ == "__main__":
    main()
