# wiredrawer

A CLI that polls your process's live socket table (via `/proc/net/tcp` and
`/proc/net/tcp6`, no root required) and will serve a local webpage rendering
every open connection as an animated subway map — trains running between
your host and remote peers, colored by protocol and port.

This is early-stage: the current code parses kernel socket snapshots into a
typed, in-memory connection list, lays that list out as a deterministic
station graph (one host station, one station per remote endpoint), serves
that graph over a small local HTTP server as an animated subway map, and
exposes all of that as a `wiredrawer watch` command. Matching individual
sockets back to the specific processes that own them is not built yet.

## Install

Requires Python 3.9+. No third-party dependencies — everything is built on
the standard library.

```sh
git clone <this-repository>
cd wiredrawer
python3 -m pip install -e .
```

## Usage

Installing the package (see Install above) puts a `wiredrawer` command on
your `PATH`:

```sh
wiredrawer watch
```

opens `http://127.0.0.1:8765/` serving the subway map for this host's own
connections (read from `/proc/net/tcp` and `/proc/net/tcp6`). Pass a pid to
watch a specific process's network namespace instead:

```sh
wiredrawer watch 1234
```

(readable without root as long as the target process shares your user).
`--host` and `--port` override the bind address, e.g.
`wiredrawer watch --port 9000`.

/proc only exists on Linux. On any other platform - or any sandbox without
/proc mounted - there is nothing for `watch` to poll, so it automatically
falls back to a small, fixed, synthetic connection list so the map still
has something to draw; pass `--demo` to use that same fallback explicitly
on a machine that does have /proc, for example to try the UI without a
live process to point at.

Everything the CLI does is also usable as a library:

```python
from wiredrawer.poller import read_connections

for conn in read_connections():
    print(conn.protocol, conn.local_addr, conn.local_port, "->",
          conn.remote_addr, conn.remote_port, conn.state)
```

`read_connections()` reads `/proc/net/tcp` and `/proc/net/tcp6` and returns a
list of `Connection` objects (protocol, local/remote address and port,
state, uid, inode, queue sizes). `parse_proc_net(text, protocol)` is the
pure function underneath it, usable directly against any snapshot text
(for example a saved fixture) without touching the filesystem.

`build_layout(connections)` turns that list into a `Layout`: a single
`"host"` station at the origin, one `Station` per distinct remote
`(address, port)` pair arranged evenly around it, and one `Edge` per
connection linking the host to its remote station. The remote stations are
ordered by their id (not by poll order), so the same connections always
produce the same layout, which is what lets the eventual UI animate trains
smoothly between polls instead of re-laying the map out from scratch:

```python
from wiredrawer.layout import build_layout
from wiredrawer.poller import read_connections

layout = build_layout(read_connections())
for station in layout.stations:
    print(station.id, station.kind, station.x, station.y)
for edge in layout.edges:
    print(edge.source, "->", edge.target, edge.connection.protocol)
```

`create_server(host, port, tcp_path, tcp6_path)` builds (but does not start)
an HTTP server that serves the subway-map page and a `/api/layout` JSON
endpoint. The page's JavaScript polls `/api/layout` every two seconds and
redraws an SVG train for each connection, looping it from the host station
to its remote peer; nothing is pushed from the server beyond that one JSON
response per poll. To try it against your own machine's live connections:

```sh
python3 -m wiredrawer.server --host 127.0.0.1 --port 8765
```

then open `http://127.0.0.1:8765/` in a browser. `wiredrawer watch` (above)
wraps this same server with pid- and demo-aware connection sources; this
form is the lower-level building block it's built from. Process-to-socket
matching (which process owns each connection) arrives in a later
milestone — right now every station label is just a remote `address:port`
pair.

`tests/fixtures/golden/` pins a fixed `/proc/net/tcp` and `/proc/net/tcp6`
snapshot against a checked-in `layout.json`: `tests/test_golden.py` parses
that snapshot, runs it through `build_layout` and `layout_to_json`, and
through a real `/api/layout` HTTP request, and asserts the result matches
the golden document byte-for-byte. A change that shifts a station's
coordinates, reorders an edge, or alters the JSON shape fails there even if
every other test still passes.

## Status

This project is being built autonomously, milestone by milestone. Each
milestone is only kept if it builds, imports cleanly, and its test suite
passes.
