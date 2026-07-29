"""Step 1 - Classifier.

Different requests genuinely need different generation strategies, so before we
plan or write anything we categorize the request and pick an age sub-band. The
output feeds the planner (what kind of arc) and the storyteller (how to pace and
what vocabulary ceiling to respect).
"""

from __future__ import annotations

from . import config
from .llm import call_json

CATEGORIES = [
    "calm_bedtime",   # soothing wind-down; gentle pacing, reassuring ending
    "adventure",      # clear conflict/climax, energetic pacing
    "moral_lesson",   # teaches a value through character action
    "friendship",     # relationship-driven, warm
    "silly_humor",    # playful, light, funny
    "educational",    # sneaks in a real-world fact or concept
    "fantasy",        # imaginative world-building
]

_SYSTEM = f"""You are the request classifier for a children's bedtime-story agent \
(target audience ages 5-10).

Classify the user's story request. Return a JSON object with EXACTLY these keys:
- "category": one of {CATEGORIES}
- "age_sub_band": one of ["5-6", "7-8", "9-10"]. Infer from cues in the request \
(e.g. "for my little one", simple words -> younger; "exciting quest" -> older). \
If there is no signal, use "{config.DEFAULT_AGE_BAND}".
- "tone": a short descriptor of the emotional tone to aim for (e.g. "cozy and \
soothing", "playful and giggly", "brave and exciting").
- "strategy_notes": one or two sentences of concrete guidance for how to write \
THIS kind of story well (pacing, how the ending should feel, what to emphasize).

Return ONLY the JSON object."""


def classify(request: str) -> dict:
    """Return {category, age_sub_band, tone, strategy_notes}."""
    result = call_json(_SYSTEM, f'Story request: "{request}"', temperature=0.2, max_tokens=300)

    # Defensive normalization so a slightly off value never breaks the pipeline.
    if result.get("category") not in CATEGORIES:
        result["category"] = "friendship"
    if result.get("age_sub_band") not in config.AGE_BANDS:
        result["age_sub_band"] = config.DEFAULT_AGE_BAND
    result.setdefault("tone", "warm and gentle")
    result.setdefault("strategy_notes", "")
    return result
