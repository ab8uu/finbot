"""FastAPI dependencies that hand routers what the composition root built.

Routers ask for collaborators here instead of constructing them, so a test can
swap any of them by building the app with different arguments.
"""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import Request

from finbot.interfaces.health_probe import IHealthProbe

HEALTH_PROBES_STATE_KEY = "health_probes"


def get_health_probes(request: Request) -> Sequence[IHealthProbe]:
    """Return the probes wired by ``create_app``."""
    probes: Sequence[IHealthProbe] = getattr(request.app.state, HEALTH_PROBES_STATE_KEY)
    return probes
