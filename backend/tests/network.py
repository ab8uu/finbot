"""Network helpers for tests that need a connection to fail fast and locally."""

from __future__ import annotations

import socket


def closed_local_port() -> int:
    """A loopback port that was free a moment ago, so connecting to it is refused."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return port
