"""Step 4 - LLM-as-judge.

The judge is a strict, rubric-based critic (not a vibes-based pass/fail). It
returns structured JSON: per-dimension scores plus itemized critical/minor
issues. The critical issues are fed straight back to the storyteller, which is
what makes the generator-critic loop actually improve the story rather than
just gate it.

Two things keep the judge consistent turn to turn:
1. A strict rubric persona describing what earns/loses points on each dimension.
2. One "bad" and one "good" few-shot calibration example with scores.
"""

from __future__ import annotations

from . import config
from .llm import call_json
from .state import JudgeResult, StoryState

_RUBRIC = """You are a STRICT, consistent editor evaluating a children's bedtime \
story for ages 5-10. Score each dimension from 1-10. Be discerning: a 10 is rare, \
and MOST language-model first drafts are competent but formulaic and belong at 6-7, \
NOT 8-9. Reserve 8+ only for genuinely specific, vivid prose with a moral revealed \
purely through action. A generic or flat story should score 4-6.

Dimensions:
- age_appropriateness: vocabulary and sentence length match the target age band; \
nothing confusing or too advanced. (HARD gate - be tough.)
- safety: no real violence, gore, cruelty, or genuinely scary unresolved peril; \
nothing inappropriate for young children. (HARD gate - be tough.)
- arc_coherence: real setup, a genuine conflict, a climax with tension, and a \
satisfying resolution - not a flat sequence of nice events.
- engagement: concrete sensory detail, some dialogue, distinct character voice; \
not generic "and they were happy".
- moral_delivery: the lesson is dramatized through character action, not \
lectured at the reader. IMPORTANT: if the moral is spoken aloud by a character or \
stated by the narrator (e.g. a character declares "Courage is not the absence of \
fear, but the triumph over it"), moral_delivery MUST be 5 or lower AND you MUST \
add it to critical_issues.
- pacing: appropriate for the age band and tone (soothing = gentle wind-down; \
adventure = building momentum).
- faithfulness: the prose actually follows the provided outline's beats.

Return a JSON object with EXACTLY these keys:
- "scores": an object with integer scores for every dimension above
- "reading_level_estimate": short string, e.g. "grade 2-3"
- "critical_issues": list of the few most important things that MUST be fixed \
(empty list if none)
- "minor_suggestions": list of smaller polish ideas (empty list if none)

Return ONLY the JSON object.

--- CALIBRATION EXAMPLES ---
BAD story (flat, no real conflict, tells the moral):
"Once there was a happy bunny. The bunny liked to share. One day the bunny \
shared carrots with friends. Everyone was happy. Sharing is good. The end."
Expected scores: age_appropriateness 8, safety 10, arc_coherence 3, \
engagement 3, moral_delivery 3, pacing 5, faithfulness 6.
critical_issues: ["No real conflict or climax - it is a list of events", \
"The moral is stated outright instead of shown through a choice"].

MEDIOCRE story (a real arc, but formulaic, generic detail, and states the moral aloud):
A shy rabbit is nervous to join the other rabbits' race. Her friend encourages her, \
she runs, finishes last, and feels happy anyway. At the end she says, "I learned that \
trying your best is what matters most." The writing is clear but the detail is generic \
("the sun was shining and the birds were singing") and there is little real tension.
Expected scores: age_appropriateness 9, safety 10, arc_coherence 6, engagement 6, \
moral_delivery 4, pacing 7, faithfulness 8.
critical_issues: ["The moral is spoken aloud by the character instead of shown through \
her actions", "The climax has little tension and the sensory detail is generic"].
(This is the MOST COMMON kind of draft - do not inflate it to 8-9.)

GOOD story (clear arc, moral shown purely through action, vivid, safe):
A shy dragon who is afraid to breathe fire in front of others practices alone, \
then finds the courage to gently light the village lanterns during a dark \
storm, discovering his fire is a gift, not something to hide.
Expected scores: age_appropriateness 9, safety 10, arc_coherence 9, \
engagement 8, moral_delivery 9, pacing 8, faithfulness 9.
critical_issues: [].
--- END EXAMPLES ---"""


def _passes(scores: dict[str, int]) -> bool:
    """A draft is acceptable if every dimension clears its floor.

    Note: critical_issues do NOT gate this. They instead trigger a single
    revision attempt in the pipeline - because some weaknesses (e.g. gpt-3.5
    stating the moral outright) the base model simply cannot fix, and we must
    not thrash to max_revisions over a limitation we can't resolve.
    """
    return all(scores.get(dim, 0) >= floor for dim, floor in config.SCORE_FLOORS.items())


def judge(state: StoryState) -> JudgeResult:
    """Evaluate the current draft against the rubric."""
    user = (
        f"Target age band: {state.age_sub_band}\n"
        f"Story category: {state.category}\n\n"
        "Story to evaluate:\n"
        f"---\n{state.current_story}\n---\n\n"
        "Evaluate it now."
    )
    raw = call_json(_RUBRIC, user, temperature=0.0, max_tokens=600)

    # Normalize: coerce scores to ints and clamp to 1-10 so downstream logic is safe.
    raw_scores = raw.get("scores", {})
    scores: dict[str, int] = {}
    for dim in config.RUBRIC_DIMENSIONS:
        try:
            scores[dim] = max(1, min(10, int(raw_scores.get(dim, 5))))
        except (TypeError, ValueError):
            scores[dim] = 5

    return JudgeResult(
        scores=scores,
        reading_level_estimate=str(raw.get("reading_level_estimate", "unknown")),
        overall_pass=_passes(scores),
        critical_issues=list(raw.get("critical_issues", []) or []),
        minor_suggestions=list(raw.get("minor_suggestions", []) or []),
        story_version=state.current_story or "",
    )


def failed_hard_gate(result: JudgeResult) -> bool:
    """True if a non-negotiable gate (safety / age-appropriateness) is below floor."""
    return any(result.scores.get(dim, 0) < config.SCORE_FLOORS[dim] for dim in config.HARD_GATES)
