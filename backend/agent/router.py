"""Step 0 - Turn router.

This is what makes the agent a real multi-turn *conversation* rather than a
one-shot pipeline. Each incoming message is classified as either:

- "new"  : start a fresh story (run the full classify -> plan -> write loop)
- "edit" : modify the story already in StoryState (apply user feedback)

The first turn of a session is always "new". After that we ask the model, since
the distinction ("make the dragon braver" vs "now tell one about a robot") is
genuinely a language-understanding problem.
"""

from __future__ import annotations

from .llm import call_json
from .state import StoryState

_SYSTEM = """You route messages in a children's storytelling chat. There is already \
a story in progress. Decide whether the user's new message is:

- "edit": a request to change or continue the CURRENT story (e.g. "make it \
funnier", "shorter please", "add a puppy", "what happens next?").
- "new": a request for a brand-new, unrelated story (e.g. "now tell me one about \
a pirate", "another story about space").

Return a JSON object: {"intent": "edit" | "new"}. Return ONLY the JSON object."""


def route_turn(state: StoryState, message: str) -> str:
    """Return "new" or "edit" for an incoming message."""
    if state.current_story is None:
        return "new"
    result = call_json(
        _SYSTEM,
        f'Current story title/topic: {state.original_request}\nUser message: "{message}"',
        temperature=0.0,
        max_tokens=50,
    )
    return "edit" if result.get("intent") == "edit" else "new"
