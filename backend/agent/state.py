"""Session state.

The single most important design decision in this project: we do NOT rely on
raw chat-history replay to give the agent "memory". Instead we keep an explicit
`StoryState` object per session and reconstruct a minimal, relevant prompt from
it on every call. This keeps token cost flat across many feedback rounds,
avoids drift from stale judge chatter, and makes the whole thing inspectable
(you can dump `state` to JSON at any point and see exactly what the agent
"remembers" and why).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


@dataclass
class JudgeResult:
    """One judge evaluation of one story draft."""

    scores: dict[str, int]
    reading_level_estimate: str
    overall_pass: bool
    critical_issues: list[str]
    minor_suggestions: list[str]
    story_version: str  # the draft this critique refers to

    def summary_line(self) -> str:
        avg = sum(self.scores.values()) / max(len(self.scores), 1)
        verdict = "PASS" if self.overall_pass else "REVISE"
        return f"{verdict} (avg {avg:.1f}/10)"


@dataclass
class StoryState:
    """Everything the agent needs to remember about a session.

    Downstream steps read from and write to this object; nothing lives in a
    hidden LLM transcript.
    """

    session_id: str
    original_request: str

    # Classifier output
    category: Optional[str] = None
    tone: Optional[str] = None
    age_sub_band: Optional[str] = None
    strategy_notes: Optional[str] = None

    # Planner output
    outline: Optional[dict[str, Any]] = None

    # Storyteller output (latest draft) + full internal critic history
    current_story: Optional[str] = None
    judge_history: list[JudgeResult] = field(default_factory=list)

    # Post-delivery, user-facing edits
    user_feedback_history: list[str] = field(default_factory=list)

    revision_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
