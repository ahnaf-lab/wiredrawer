"""Serve the subway-map UI and a JSON layout endpoint over HTTP.

The HTTP surface is intentionally tiny and fully whitelisted: a handful of
static files (HTML/CSS/JS) at fixed paths, plus one JSON endpoint,
`/api/layout`, that the page's JavaScript polls on an interval. Every
`/api/layout` request re-derives the layout from a fresh read of the
connection source, so a client that keeps polling sees the live socket
table rather than a snapshot taken when the server started.

Static file paths are served from a fixed, in-code map rather than from
the request path, so a request can never cause a read outside the
`static/` directory bundled with this package.
"""

from __future__ import annotations

import argparse
import importlib.resources
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from .layout import Layout, build_layout
from .poller import Connection, DEFAULT_TCP_PATH, DEFAULT_TCP6_PATH, read_connections

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765

LAYOUT_PATH = "/api/layout"

# Fixed map of request path -> bundled static file. Never derived from
# the request itself, so there is no path to traverse.
_STATIC_ROUTES = {
    "/": "index.html",
    "/index.html": "index.html",
    "/app.js": "app.js",
    "/style.css": "style.css",
}

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
}


def _content_type(filename: str) -> str:
    for suffix, content_type in _CONTENT_TYPES.items():
        if filename.endswith(suffix):
            return content_type
    return "application/octet-stream"


def _read_static(filename: str) -> bytes:
    resource = importlib.resources.files("wiredrawer") / "static" / filename
    return resource.read_bytes()


def layout_to_json(layout: Layout) -> dict:
    """Convert a `Layout` into a plain, JSON-serializable dict."""
    return {
        "stations": [
            {
                "id": station.id,
                "label": station.label,
                "kind": station.kind,
                "x": station.x,
                "y": station.y,
            }
            for station in layout.stations
        ],
        "edges": [
            {
                "source": edge.source,
                "target": edge.target,
                "protocol": edge.connection.protocol,
                "local_port": edge.connection.local_port,
                "remote_port": edge.connection.remote_port,
                "state": edge.connection.state,
            }
            for edge in layout.edges
        ],
    }


def make_handler(
    connection_source: Callable[[], list[Connection]],
) -> type[BaseHTTPRequestHandler]:
    """Build a `BaseHTTPRequestHandler` bound to `connection_source`.

    `connection_source` is called fresh on every `/api/layout` request;
    passing it in (rather than hard-coding `read_connections`) is what
    lets tests serve a fixed connection list without touching `/proc`.
    """

    class Handler(BaseHTTPRequestHandler):
        server_version = "wiredrawer/0.1"

        def log_message(self, format, *args):  # noqa: A002 - stdlib signature
            pass  # keep test/CLI output quiet; errors still raise

        def do_GET(self):
            if self.path == LAYOUT_PATH:
                self._serve_layout()
            elif self.path in _STATIC_ROUTES:
                self._serve_static(_STATIC_ROUTES[self.path])
            else:
                self.send_error(404, "not found")

        def _serve_layout(self):
            layout = build_layout(connection_source())
            body = json.dumps(layout_to_json(layout)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _serve_static(self, filename):
            try:
                data = _read_static(filename)
            except OSError:
                self.send_error(404, "not found")
                return
            self.send_response(200)
            self.send_header("Content-Type", _content_type(filename))
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def create_server(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    tcp_path: str = DEFAULT_TCP_PATH,
    tcp6_path: str = DEFAULT_TCP6_PATH,
) -> ThreadingHTTPServer:
    """Build (but do not start) the wiredrawer HTTP server.

    Binding `port=0` asks the OS for an ephemeral free port, which is
    what tests use to avoid colliding with a real service.
    """
    handler = make_handler(lambda: read_connections(tcp_path, tcp6_path))
    return ThreadingHTTPServer((host, port), handler)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Serve the wiredrawer subway map over HTTP."
    )
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    args = parser.parse_args(argv)

    server = create_server(host=args.host, port=args.port)
    try:
        print(f"wiredrawer serving on http://{args.host}:{server.server_port}")
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
