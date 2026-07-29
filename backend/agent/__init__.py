"""Bedtime Stories agent package.

A safety-first, multi-turn bedtime-story agent built as a
classify -> plan -> write -> judge -> revise pipeline (a generator-critic loop).
See docs/architecture for the block diagram and design rationale.
"""

from .pipeline import DraftRecord, TurnResult, handle_turn
from .state import JudgeResult, StoryState

__all__ = ["handle_turn", "TurnResult", "DraftRecord", "StoryState", "JudgeResult"]
