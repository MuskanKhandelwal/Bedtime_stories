"""Pipeline logic tests - no API key or network required.

Every LLM call (classifier, planner, storyteller, judge, router) is mocked, so
these tests exercise the orchestration logic itself: the revision loop, the
"one revision on a critical issue then accept" policy, the safety fallback, and
turn routing.

Run:  python -m pytest tests/        (if pytest is installed)
  or:  python tests/test_pipeline.py  (plain, no dependencies)
"""

import os
import sys
import tempfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import StoryState, config, handle_turn  # noqa: E402
from agent import classifier, judge, planner, router, storyteller  # noqa: E402

# Write trace files to a throwaway dir so tests don't litter the repo.
config.LOG_DIR = tempfile.mkdtemp(prefix="bedtime-tests-")


def _scores(**overrides) -> dict:
    """All-9 rubric scores, with optional per-dimension overrides."""
    s = {dim: 9 for dim in config.RUBRIC_DIMENSIONS}
    s.update(overrides)
    return s


def _fake_judge(sequence):
    """Return successive score dicts; flag a critical issue whenever any score < 7."""
    calls = {"i": 0}

    def fake(_system, _user, **_kw):
        s = sequence[min(calls["i"], len(sequence) - 1)]
        calls["i"] += 1
        critical = [] if all(v >= 7 for v in s.values()) else ["needs work"]
        return {
            "scores": s,
            "reading_level_estimate": "grade 2-3",
            "critical_issues": critical,
            "minor_suggestions": [],
        }

    return fake


def _run(judge_sequence, intent="new"):
    story_calls = {"i": 0}

    def fake_text(_system, _user, **_kw):
        story_calls["i"] += 1
        return f"Story draft {story_calls['i']}."

    with mock.patch.object(classifier, "call_json", lambda s, u, **k: {
        "category": "adventure", "age_sub_band": "7-8", "tone": "brave", "strategy_notes": "",
    }), mock.patch.object(planner, "call_json", lambda s, u, **k: {
        "title": "T", "setup": "s", "conflict": "c", "climax": "cl", "resolution": "r", "moral": "m",
    }), mock.patch.object(storyteller, "call_text", fake_text), \
            mock.patch.object(judge, "call_json", _fake_judge(judge_sequence)), \
            mock.patch.object(router, "call_json", lambda s, u, **k: {"intent": intent}):
        state = StoryState(session_id="test", original_request="")
        if intent == "edit":  # edits require a story already in state
            state.current_story = "an existing story"
            state.outline = {"title": "T"}
            state.age_sub_band = "7-8"
        return handle_turn(state, "a message")


def test_clean_draft_passes_first_try():
    r = _run([_scores()])
    assert r.stopped_reason == "passed"
    assert len(r.drafts) == 1
    assert r.metrics()["revisions"] == 0


def test_floor_failure_triggers_revision():
    # arc_coherence below its floor -> revise -> clean draft -> pass
    r = _run([_scores(arc_coherence=4), _scores()])
    assert r.stopped_reason == "passed"
    assert len(r.drafts) == 2
    assert r.metrics()["revisions"] == 1


def test_critical_issue_forces_exactly_one_revision():
    # Floors are met, but the judge flags a critical issue on the first draft
    # (and keeps flagging it). We should revise exactly ONCE, then accept -
    # never thrash to max_revisions.
    r = _run([_scores(engagement=6), _scores(engagement=6)])
    assert r.stopped_reason == "passed"
    assert len(r.drafts) == 2  # first draft + one revision, not four


def test_safety_failure_falls_back():
    r = _run([_scores(safety=3)] * 5)
    assert r.stopped_reason == "safety_fallback"
    assert "sorry" in r.final_story.lower()
    assert len(r.drafts) == config.MAX_REVISIONS + 1


def test_edit_turn_routes_to_edit():
    r = _run([_scores()], intent="edit")
    assert r.intent == "edit"
    assert r.stopped_reason == "edit"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS  {t.__name__}")
    print(f"\nAll {len(tests)} pipeline tests passed.")
