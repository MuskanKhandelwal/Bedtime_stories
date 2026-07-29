"""Step 3 - Storyteller.

The only step that emits free prose. It is given hard constraints as a system
prompt (word target, reading-level ceiling, tone) plus the outline as a
must-follow scaffold, and writes within each beat. It has three entry points:

- write_first_draft:   outline -> prose
- revise_with_judge:   internal critic loop (address judge feedback)
- revise_with_feedback: user-facing edits after the story is delivered
"""

from __future__ import annotations

import json

from . import config
from .llm import call_text
from .state import StoryState


def _system_prompt(state: StoryState) -> str:
    band = config.AGE_BANDS.get(state.age_sub_band, config.AGE_BANDS[config.DEFAULT_AGE_BAND])
    lo, hi = band["word_target"]
    return (
        "You are a warm, imaginative children's storyteller who writes bedtime "
        "stories for kids ages 5-10.\n\n"
        "Hard constraints for THIS story:\n"
        f"- Target age band: {state.age_sub_band} ({band['reading_level']} reading level).\n"
        f"- {band['guidance']}\n"
        f"- Length: aim for {lo}-{hi} words.\n"
        f"- Tone: {state.tone}.\n"
        "- Follow the provided outline as a scaffold: hit every beat (setup, "
        "conflict, climax, resolution) in order, but write freely within each.\n"
        "- Teach the moral through what characters DO, never by lecturing the reader.\n"
        "- Keep it safe: no real violence, no gore, no genuinely scary peril "
        "without a swift and reassuring resolution.\n"
        "- Include some dialogue and concrete sensory detail so it feels alive.\n"
        "- Write ONLY the story prose (no title header, no notes)."
    )


def write_first_draft(state: StoryState) -> str:
    """Expand the outline into the first prose draft."""
    user = (
        f'Original request: "{state.original_request}"\n\n'
        f"Outline to follow:\n{json.dumps(state.outline, indent=2)}\n\n"
        "Write the story now."
    )
    return call_text(_system_prompt(state), user, temperature=0.8, max_tokens=1400)


def revise_with_judge(state: StoryState) -> str:
    """Revise the current draft to address the latest judge critique.

    Only the LATEST critique is fed back - older judge chatter is intentionally
    left out to avoid the model chasing stale feedback.
    """
    latest = state.judge_history[-1]
    issues = "\n".join(f"- {i}" for i in latest.critical_issues) or "- (none)"
    suggestions = "\n".join(f"- {s}" for s in latest.minor_suggestions) or "- (none)"
    user = (
        "Here is the current draft of the story:\n"
        f"---\n{state.current_story}\n---\n\n"
        "A strict editor reviewed it. Address this feedback while keeping the "
        "same characters and the outline's arc intact.\n\n"
        f"Must fix (critical):\n{issues}\n\n"
        f"Nice to improve (minor):\n{suggestions}\n\n"
        f"Outline to stay faithful to:\n{json.dumps(state.outline, indent=2)}\n\n"
        "Rewrite the full story."
    )
    return call_text(_system_prompt(state), user, temperature=0.7, max_tokens=1400)


def revise_with_feedback(state: StoryState, note: str) -> str:
    """Apply a user's post-delivery change request.

    Feeds the current story + outline + the new instruction, plus the list of
    PRIOR requests, so a later edit does not silently undo an earlier one.
    """
    prior = state.user_feedback_history[:-1]  # everything before the note we're applying
    prior_block = (
        "Also keep honoring these earlier requests: " + "; ".join(prior)
        if prior
        else "There are no earlier change requests to preserve."
    )
    user = (
        "Here is the current story:\n"
        f"---\n{state.current_story}\n---\n\n"
        f'The reader asked for this change: "{note}"\n\n'
        "Revise the story accordingly. Keep the same characters and overall arc.\n"
        f"{prior_block}\n\n"
        f"Outline for reference:\n{json.dumps(state.outline, indent=2)}\n\n"
        "Rewrite the full story."
    )
    return call_text(_system_prompt(state), user, temperature=0.8, max_tokens=1400)
