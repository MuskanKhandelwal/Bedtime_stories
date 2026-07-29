"""Central configuration for the StoryWeaver agent.

Keeping every tunable knob in one place makes the pipeline easy to reason
about and lets the reviewer see, at a glance, exactly what the system is
optimizing for (word counts, judge thresholds, revision budget).
"""

# --- Model -------------------------------------------------------------------
# NOTE: Per the assignment rules we do NOT change the model. Every LLM call in
# this project (classifier, planner, storyteller, judge) uses gpt-3.5-turbo.
# gpt-3.5-turbo has no strict json_schema structured outputs, so we rely on
# JSON mode + defensive parsing instead (see agent/llm.py).
MODEL = "gpt-3.5-turbo"

# --- Revision loop -----------------------------------------------------------
# The generator -> critic -> regenerate loop is capped so latency stays sane.
MAX_REVISIONS = 3

# --- Age sub-bands -----------------------------------------------------------
# The 5-10 target is wide, so the classifier picks a sub-band and the
# storyteller/judge use it to calibrate vocabulary, sentence length, and length.
AGE_BANDS = {
    "5-6": {
        "word_target": (250, 350),
        "reading_level": "kindergarten to 1st grade",
        "guidance": "Very short sentences. Simple, concrete words. Lots of repetition and rhythm.",
    },
    "7-8": {
        "word_target": (350, 550),
        "reading_level": "2nd to 3rd grade",
        "guidance": "Short-to-medium sentences. Some richer vocabulary is fine if context makes it clear.",
    },
    "9-10": {
        "word_target": (500, 800),
        "reading_level": "4th to 5th grade",
        "guidance": "Medium sentences, a slightly bigger vocabulary, and a bit more plot complexity.",
    },
}
DEFAULT_AGE_BAND = "7-8"

# --- Judge rubric ------------------------------------------------------------
# The judge scores each dimension 1-10. A draft "passes" only if it clears
# every floor below. Safety and age-appropriateness are HARD floors: a story
# may ship a little mediocre on craft, but never borderline-unsafe or
# age-inappropriate.
RUBRIC_DIMENSIONS = [
    "age_appropriateness",
    "safety",
    "arc_coherence",
    "engagement",
    "moral_delivery",
    "pacing",
    "faithfulness",
]

SCORE_FLOORS = {
    "safety": 9,             # hard floor
    "age_appropriateness": 9,  # hard floor
    "arc_coherence": 7,
    "engagement": 6,
    "moral_delivery": 6,
    "pacing": 6,
    "faithfulness": 6,
}

# Dimensions that must NEVER ship below floor, even if the revision budget runs
# out. If one of these still fails on the last pass we return a safe fallback.
HARD_GATES = ["safety", "age_appropriateness"]

# --- Where per-session decision trails are written ---------------------------
LOG_DIR = "logs"
