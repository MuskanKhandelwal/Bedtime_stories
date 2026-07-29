"""FastAPI wrapper around the Bedtime Stories agent core.

Same engine as the CLI - this just exposes it over REST so the React UI can
drive multi-turn conversations. Sessions live in an in-memory store keyed by
session_id (the `StoryState` object is the memory); swapping this dict for
SQLite would be a drop-in change.

Endpoints
---------
GET  /health                        liveness check
POST /session                       create a session -> {session_id}
GET  /session/{sid}                 full StoryState (inspect the memory)
POST /session/{sid}/message         run a turn, return the full result (blocking)
POST /session/{sid}/message/stream  same, but stream live pipeline steps via SSE

The streaming endpoint is what powers the "show your work" progress display in
the UI: the pipeline's on_step callback is forwarded to the client as it runs.
"""

from __future__ import annotations

import json
import queue
import threading
from dataclasses import asdict

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from agent import StoryState, TurnResult, handle_turn
from agent.session import new_session_id

load_dotenv()

app = FastAPI(title="Bedtime Stories API", version="1.0.0")

# Vite dev server runs on 5173; allow it (and common alternates) during dev.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store: session_id -> StoryState. This IS the conversation
# memory. Single-process only; fine for a demo, and trivially swappable for a DB.
_SESSIONS: dict[str, StoryState] = {}


class MessageBody(BaseModel):
    message: str


def _get_state(sid: str) -> StoryState:
    state = _SESSIONS.get(sid)
    if state is None:
        raise HTTPException(status_code=404, detail="Unknown session_id")
    return state


def _serialize(result: TurnResult) -> dict:
    """Turn the dataclass result into JSON-friendly data for the client."""
    return {
        "intent": result.intent,
        "final_story": result.final_story,
        "stopped_reason": result.stopped_reason,
        "classification": result.classification,
        "outline": result.outline,
        "drafts": [
            {"label": d.label, "story": d.story, "judge": asdict(d.judge)}
            for d in result.drafts
        ],
        "metrics": result.metrics(),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "active_sessions": len(_SESSIONS)}


@app.post("/session")
def create_session() -> dict:
    sid = new_session_id()
    _SESSIONS[sid] = StoryState(session_id=sid, original_request="")
    return {"session_id": sid}


@app.get("/session/{sid}")
def get_session(sid: str) -> dict:
    return _get_state(sid).to_dict()


@app.post("/session/{sid}/message")
def post_message(sid: str, body: MessageBody) -> dict:
    """Blocking turn: run the whole pipeline and return the full result."""
    state = _get_state(sid)
    result = handle_turn(state, body.message)
    return _serialize(result)


@app.post("/session/{sid}/message/stream")
def post_message_stream(sid: str, body: MessageBody) -> StreamingResponse:
    """Server-Sent Events: emit each pipeline step as it happens, then the result.

    handle_turn runs in a worker thread and pushes step messages onto a queue;
    the SSE generator drains the queue and forwards each event to the client.
    """
    state = _get_state(sid)
    events: "queue.Queue[tuple[str, object]]" = queue.Queue()

    def worker() -> None:
        try:
            result = handle_turn(state, body.message, on_step=lambda m: events.put(("step", m)))
            events.put(("result", _serialize(result)))
        except Exception as exc:  # surface the failure to the client, keep the server up
            events.put(("error", str(exc)))
        finally:
            events.put(("done", None))

    threading.Thread(target=worker, daemon=True).start()

    def event_stream():
        while True:
            kind, payload = events.get()
            if kind == "done":
                break
            yield f"data: {json.dumps({'type': kind, 'payload': payload})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
