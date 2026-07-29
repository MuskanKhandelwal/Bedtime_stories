"""Session id helper, shared by the CLI and the API."""

from __future__ import annotations

import uuid


def new_session_id() -> str:
    """Short, human-readable session id (also used as the trace filename)."""
    return uuid.uuid4().hex[:8]
