"""Parse /proc/net/tcp and /proc/net/tcp6 snapshots into typed connections.

The kernel exposes each socket's local/remote address as a hex-encoded
32-bit (IPv4) or 128-bit (IPv6) integer in host byte order, which on every
supported platform is little-endian. That is the opposite of the big-endian
byte order humans read dotted/colon addresses in, and for IPv6 the integer
is split into four 32-bit words that each need swapping independently
rather than the whole 16 bytes at once. Getting this wrong silently
produces a validly-formatted but wrong IP address, so it is worth spelling
out here rather than leaving it as an unexplained byte-order reversal.
"""

from __future__ import annotations

import socket
from dataclasses import dataclass

# include/net/tcp_states.h
TCP_STATES = {
    "01": "ESTABLISHED",
    "02": "SYN_SENT",
    "03": "SYN_RECV",
    "04": "FIN_WAIT1",
    "05": "FIN_WAIT2",
    "06": "TIME_WAIT",
    "07": "CLOSE",
    "08": "CLOSE_WAIT",
    "09": "LAST_ACK",
    "0A": "LISTEN",
    "0B": "CLOSING",
    "0C": "NEW_SYN_RECV",
}

DEFAULT_TCP_PATH = "/proc/net/tcp"
DEFAULT_TCP6_PATH = "/proc/net/tcp6"


@dataclass(frozen=True)
class Connection:
    protocol: str
    local_addr: str
    local_port: int
    remote_addr: str
    remote_port: int
    state: str
    uid: int
    inode: int
    tx_queue: int
    rx_queue: int


def _decode_ipv4(hex_addr: str) -> str:
    raw = bytes.fromhex(hex_addr)
    return socket.inet_ntoa(raw[::-1])


def _decode_ipv6(hex_addr: str) -> str:
    raw = bytes.fromhex(hex_addr)
    words = (raw[i : i + 4][::-1] for i in range(0, len(raw), 4))
    return socket.inet_ntop(socket.AF_INET6, b"".join(words))


def _decode_address(hex_pair: str, protocol: str) -> tuple[str, int]:
    hex_addr, hex_port = hex_pair.split(":")
    port = int(hex_port, 16)
    if protocol == "tcp":
        addr = _decode_ipv4(hex_addr)
    else:
        addr = _decode_ipv6(hex_addr)
    return addr, port


def parse_proc_net(text: str, protocol: str) -> list[Connection]:
    """Parse the body of /proc/net/tcp or /proc/net/tcp6 into Connections.

    `protocol` must be "tcp" or "tcp6" and selects the address width used
    to decode the hex-encoded local/remote address columns.
    """
    if protocol not in ("tcp", "tcp6"):
        raise ValueError(f"unsupported protocol: {protocol!r}")

    connections = []
    lines = text.splitlines()
    for line in lines[1:]:  # skip header row
        line = line.strip()
        if not line:
            continue
        fields = line.split()
        # sl local_address rem_address st tx_rx_queue tr:tm->when retrnsmt uid timeout inode
        local_addr, local_port = _decode_address(fields[1], protocol)
        remote_addr, remote_port = _decode_address(fields[2], protocol)
        state = TCP_STATES.get(fields[3].upper(), fields[3])
        tx_queue_hex, rx_queue_hex = fields[4].split(":")
        uid = int(fields[7])
        inode = int(fields[9])
        connections.append(
            Connection(
                protocol=protocol,
                local_addr=local_addr,
                local_port=local_port,
                remote_addr=remote_addr,
                remote_port=remote_port,
                state=state,
                uid=uid,
                inode=inode,
                tx_queue=int(tx_queue_hex, 16),
                rx_queue=int(rx_queue_hex, 16),
            )
        )
    return connections


def read_connections(
    tcp_path: str = DEFAULT_TCP_PATH,
    tcp6_path: str = DEFAULT_TCP6_PATH,
) -> list[Connection]:
    """Read and parse the live /proc/net/tcp(6) tables for this host.

    Missing files (e.g. IPv6 disabled) are treated as empty rather than
    raising, since a process can legitimately have no sockets of a kind.
    """
    connections: list[Connection] = []
    for path, protocol in ((tcp_path, "tcp"), (tcp6_path, "tcp6")):
        try:
            with open(path, encoding="ascii") as handle:
                text = handle.read()
        except FileNotFoundError:
            continue
        connections.extend(parse_proc_net(text, protocol))
    return connections
