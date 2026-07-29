"""Decision-trail logging.

Every turn writes the full session state and the turn's trace to
logs/<session_id>.json. This costs nothing and gives a complete, inspectable
record of what the agent decided and why - useful for debugging and for walking
through the design.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, is_dataclass
from typing import Any

from . import config
from .state import StoryState


def write_trace(state: StoryState, turn_result: Any) -> str:
    """Persist the session state + latest turn result. Returns the file path."""
    os.makedirs(config.LOG_DIR, exist_ok=True)
    path = os.path.join(config.LOG_DIR, f"{state.session_id}.json")

    turn = asdict(turn_result) if is_dataclass(turn_result) else turn_result
    payload = {"state": state.to_dict(), "latest_turn": turn}

    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return path
