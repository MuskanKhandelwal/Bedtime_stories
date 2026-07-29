"""Thin wrapper around the OpenAI client.

Two design points worth calling out:

1. The client is created lazily so the modules can be imported (and unit
   tests / compile checks can run) without an API key present.
2. `call_json` wraps JSON-mode calls with a single defensive retry. Because we
   are pinned to gpt-3.5-turbo we cannot use strict `json_schema` structured
   outputs, so we use JSON mode and re-ask once if the model returns something
   that does not parse.
"""

from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

from . import config

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    """Create the OpenAI client on first use (reads OPENAI_API_KEY from env)."""
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


def call_text(
    system: str,
    user: str,
    *,
    temperature: float = 0.7,
    max_tokens: int = 1200,
) -> str:
    """Single-turn call that returns free-form text (used by the storyteller)."""
    resp = _get_client().chat.completions.create(
        model=config.MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return (resp.choices[0].message.content or "").strip()


def call_json(
    system: str,
    user: str,
    *,
    temperature: float = 0.2,
    max_tokens: int = 800,
) -> dict[str, Any]:
    """Single-turn call constrained to JSON mode, with one defensive retry.

    Returns a parsed dict. Raises ValueError if the model cannot produce valid
    JSON after the retry (the pipeline turns this into a graceful fallback).
    """
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    for attempt in range(2):
        resp = _get_client().chat.completions.create(
            model=config.MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content or ""
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Feed the bad output back and ask for strict JSON one more time.
            messages.append({"role": "assistant", "content": content})
            messages.append(
                {
                    "role": "user",
                    "content": "That was not valid JSON. Reply with ONLY a valid JSON object, nothing else.",
                }
            )
    raise ValueError("Model did not return valid JSON after retry.")
