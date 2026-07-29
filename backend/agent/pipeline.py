"""Orchestrator: ties the components together into a bounded generator-critic loop.

Public entry point is `handle_turn`, which routes each message to either a fresh
story generation or an edit of the current story, and returns a `TurnResult`
carrying the final story plus the full trace (classification, outline, every
draft + its judge scores) so the caller can "show its work".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

from . import classifier, config, judge, planner, router, storyteller, trace
from .state import JudgeResult, StoryState

# Callback used to report progress to the UI/CLI (e.g. "Writing the first draft…").
StepCallback = Callable[[str], None]

_SAFE_FALLBACK = (
    "I'm sorry - I couldn't craft a version of this story I felt was gentle and "
    "safe enough for a young child. Could we try a slightly different idea?"
)


@dataclass
class DraftRecord:
    """One draft and the judge's verdict on it."""

    label: str
    story: str
    judge: JudgeResult


@dataclass
class TurnResult:
    intent: str  # "new" | "edit"
    final_story: str
    stopped_reason: str  # "passed" | "max_revisions" | "safety_fallback" | "edit"
    classification: Optional[dict] = None
    outline: Optional[dict] = None
    drafts: list[DraftRecord] = field(default_factory=list)

    def metrics(self) -> dict:
        """Aggregate stats for this turn - the 'analyze outcomes' view."""
        revisions = max(len(self.drafts) - 1, 0)
        safety_catches = sum(
            1 for d in self.drafts if d.judge.scores.get("safety", 10) < config.SCORE_FLOORS["safety"]
        )
        first_avg = _avg(self.drafts[0].judge.scores) if self.drafts else 0.0
        final_avg = _avg(self.drafts[-1].judge.scores) if self.drafts else 0.0
        return {
            "revisions": revisions,
            "safety_catches": safety_catches,
            "first_draft_avg": round(first_avg, 2),
            "final_avg": round(final_avg, 2),
            "score_delta": round(final_avg - first_avg, 2),
        }


def _avg(scores: dict[str, int]) -> float:
    return sum(scores.values()) / max(len(scores), 1)


def _noop(_msg: str) -> None:
    pass


def _reset_for_new_story(state: StoryState, request: str) -> None:
    """Clear per-story fields while keeping the session identity."""
    state.original_request = request
    state.category = state.tone = state.age_sub_band = state.strategy_notes = None
    state.outline = None
    state.current_story = None
    state.judge_history = []
    state.user_feedback_history = []
    state.revision_count = 0


def _generate_new_story(state: StoryState, on_step: StepCallback) -> TurnResult:
    on_step("Classifying your request…")
    cls = classifier.classify(state.original_request)
    state.category = cls["category"]
    state.age_sub_band = cls["age_sub_band"]
    state.tone = cls["tone"]
    state.strategy_notes = cls["strategy_notes"]

    on_step("Planning the story arc…")
    state.outline = planner.plan(state)

    on_step("Writing the first draft…")
    state.current_story = storyteller.write_first_draft(state)

    drafts: list[DraftRecord] = []
    stopped_reason = "passed"

    while True:
        on_step("Judging the draft against the rubric…")
        result = judge.judge(state)
        state.judge_history.append(result)
        label = "First draft" if not drafts else f"Revision {len(drafts)}"
        drafts.append(DraftRecord(label=label, story=state.current_story or "", judge=result))

        # Accept when the draft clears the floors. Exception: if the judge
        # raised a critical issue and we have NOT revised yet, spend one
        # revision trying to fix it. After that one attempt we accept a
        # floor-meeting draft even if a critical issue persists, so we never
        # thrash to max_revisions over something the base model can't fix.
        force_one_revision = bool(result.critical_issues) and state.revision_count == 0
        if result.overall_pass and not force_one_revision:
            stopped_reason = "passed"
            break

        if state.revision_count >= config.MAX_REVISIONS:
            # Out of revision budget. Never ship a story that still fails a hard gate.
            if judge.failed_hard_gate(result):
                state.current_story = _SAFE_FALLBACK
                stopped_reason = "safety_fallback"
            else:
                stopped_reason = "max_revisions"
            break

        on_step(f"Revising to address the judge's feedback (round {state.revision_count + 1})…")
        state.current_story = storyteller.revise_with_judge(state)
        state.revision_count += 1

    return TurnResult(
        intent="new",
        final_story=state.current_story or "",
        stopped_reason=stopped_reason,
        classification=cls,
        outline=state.outline,
        drafts=drafts,
    )


def _apply_edit(state: StoryState, note: str, on_step: StepCallback) -> TurnResult:
    state.user_feedback_history.append(note)

    on_step("Revising the story with your feedback…")
    state.current_story = storyteller.revise_with_feedback(state, note)

    # Re-judge after an edit so a user request can never push the story past the
    # safety / age gates. One corrective pass if it does.
    on_step("Double-checking the revised story…")
    result = judge.judge(state)
    state.judge_history.append(result)
    drafts = [DraftRecord(label="Edited", story=state.current_story or "", judge=result)]
    stopped_reason = "edit"

    if judge.failed_hard_gate(result):
        on_step("Fixing a safety/age issue introduced by the edit…")
        state.current_story = storyteller.revise_with_judge(state)
        result = judge.judge(state)
        state.judge_history.append(result)
        drafts.append(DraftRecord(label="Edited (corrected)", story=state.current_story or "", judge=result))
        if judge.failed_hard_gate(result):
            state.current_story = _SAFE_FALLBACK
            stopped_reason = "safety_fallback"

    return TurnResult(
        intent="edit",
        final_story=state.current_story or "",
        stopped_reason=stopped_reason,
        outline=state.outline,
        drafts=drafts,
    )


def handle_turn(state: StoryState, message: str, on_step: Optional[StepCallback] = None) -> TurnResult:
    """Route and process one conversational turn. Persists a trace afterwards."""
    step = on_step or _noop
    intent = router.route_turn(state, message)

    if intent == "new":
        _reset_for_new_story(state, message)
        result = _generate_new_story(state, step)
    else:
        result = _apply_edit(state, message, step)

    trace.write_trace(state, result)
    return result
