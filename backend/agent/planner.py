"""Step 2 - Planner.

The single highest-leverage step. Rather than asking the model to "write a story
with a good arc" in one shot (arcs come out mushy), we force it to first emit a
structured outline, then have the storyteller expand that outline into prose.
This outline-then-expand pattern dramatically improves arc coherence and gives
the judge something concrete to check faithfulness against.
"""

from __future__ import annotations

from .llm import call_json
from .state import StoryState

_SYSTEM = """You are a master children's story planner. You design the skeleton of a \
bedtime story for ages 5-10 BEFORE any prose is written.

Given a request and its classification, produce a JSON outline with EXACTLY these keys:
- "title": a short, inviting title
- "characters": a list of {"name": ..., "description": ...} (keep it small, 1-3)
- "setting": one sentence establishing where/when
- "setup": the opening situation (1-2 sentences)
- "conflict": the central problem the main character faces (1-2 sentences). \
It must be a real, age-appropriate problem - a worry, a mistake, a challenge - \
never graphic danger or genuine terror.
- "climax": the turning point where the character faces the problem head-on
- "resolution": how it is resolved in a satisfying, reassuring way
- "moral": the takeaway, stated plainly for the planner's reference
- "moral_shown_through": describe the specific ACTION or choice by a character \
that teaches the moral, so it is dramatized, not narrated.

Keep everything age-appropriate and emotionally warm. Return ONLY the JSON object."""


def plan(state: StoryState) -> dict:
    """Build a structured story outline from the classified request."""
    band = state.age_sub_band
    user = (
        f'Story request: "{state.original_request}"\n'
        f"Category: {state.category}\n"
        f"Target age band: {band}\n"
        f"Tone to aim for: {state.tone}\n"
        f"Strategy notes: {state.strategy_notes}\n\n"
        "Design the outline now."
    )
    return call_json(_SYSTEM, user, temperature=0.6, max_tokens=700)
