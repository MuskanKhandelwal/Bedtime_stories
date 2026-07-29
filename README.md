# Bedtime Stories 🌙

A safety-first, multi-turn bedtime story agent for ages 5 to 10. Instead of asking
the model to "write a good story" in one shot, it runs a pipeline that classifies,
plans, writes, judges, and revises the story (a generator and critic loop), and it
shows its work.

---

## Problem
Turn a one-line request (like "a shy dragon" or "a story about sharing") into a
bedtime story that is **age-appropriate, safe, and well structured**: a real
beginning, a problem, and an ending, with a lesson shown through what the characters
do rather than stated outright. A single model call does this unreliably. The goal is
a system that produces good stories consistently and can take feedback.

## User
A parent or caregiver telling a bedtime story to a child aged 5 to 10. They want a
clean story and the ability to say "make it funnier" or "shorter" and have it stay
consistent. A second user is the evaluator, who can open the trace panel to see how
the agent reasoned.

## Input
Plain, conversational text:
- **New story:** `"a tiny turtle who is scared to swim"`
- **Edit (multi-turn):** `"make it funnier"`, `"a bit shorter"`, `"add a new friend"`
- The UI also shows 2 to 3 theme suggestion chips as shortcuts. You can still type anything.

## Output
The finished story, plus an optional trace of how it was made: the request type
(category, age band, tone), the planned outline, and every draft with the judge's
scores and any issues it caught.

---

## Run

**Prerequisites:** Python 3.10+, Node 18+, and your own OpenAI API key.

**1. Set up the backend and add your key** (used by both the CLI and the web app):
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then paste your OPENAI_API_KEY into .env
```

**2. Pick how you want to run it:**

**Option A: CLI** (fastest, and it meets the assignment on its own):
```bash
python main.py                # from backend/, with the venv activated
```

**Option B: Web app** (FastAPI + React), two terminals:
```bash
# terminal 1: backend API (from backend/, venv activated)
python -m uvicorn api:app --port 8000
```
```bash
# terminal 2: frontend
cd frontend && npm install && npm run dev     # then open http://localhost:5173
```

> The model is pinned to `gpt-3.5-turbo` as required. Never commit your key. `.env` is gitignored.

---

## Demo

Two front-ends over one engine (see **Run** above).

> _(Add a short screen recording or GIF of the web app here. See "Limitations and next
> steps" for why a recording beats a public deploy for this project.)_

---

## Architecture

**The system at a glance:** the user, the storyteller, the judge, and the loops between them.

![How Bedtime Stories works, block diagram](docs/architecture.svg)

**The flow of prompts:** what each step puts into the prompt and what the model returns.
Every step reads its inputs from `StoryState` and writes its output back. Four steps
return JSON. Only the storyteller and reviser write prose.

```
1. Classifier   in: the user's request                     -> out: category, age band, tone         [JSON]
2. Planner      in: request + classification                -> out: outline (setup, problem,         [JSON]
                                                                     climax, ending, lesson)
3. Storyteller  in: outline + rules (age, length, tone)     -> out: the story                        [prose]
4. Judge        in: story + rubric + 3 scored examples      -> out: scores 1 to 10 + issues to fix   [JSON]
5. Reviser      in: draft + judge's issues + outline        -> out: improved story, back to step 4   [prose]

Later edits ("make it funnier") reuse step 5: current story + your note + earlier notes -> new prose.
```

| Component | File | Role |
|---|---|---|
| Turn router | [router.py](backend/agent/router.py) | new story or edit |
| Classifier | [classifier.py](backend/agent/classifier.py) | category, tone, age band |
| Planner | [planner.py](backend/agent/planner.py) | JSON story outline (the plan) |
| Storyteller | [storyteller.py](backend/agent/storyteller.py) | prose, plus judge and user revisions |
| Judge | [judge.py](backend/agent/judge.py) | scoring plus the safety gate |
| Orchestrator | [pipeline.py](backend/agent/pipeline.py) | runs the steps and the revision loop |
| Memory | [state.py](backend/agent/state.py) | `StoryState` |
| LLM wrapper | [llm.py](backend/agent/llm.py) | JSON mode plus a retry |
| API | [api.py](backend/api.py) | FastAPI, streams the live steps |
| UI | [frontend/src](frontend/src) | React + Vite + Tailwind chat |

---

## Design decisions and trade-offs

1. **Plan and write are separate steps (outline first, then expand).** A planner writes
   a JSON outline, and the storyteller only turns that outline into prose. Trade-off: one
   extra model call per story, in exchange for much better structure and a clear target
   the judge can check against.
2. **A judge that gives specific feedback, not just pass or fail.** The judge returns a
   list of `critical_issues`, which go back to the storyteller (up to 3 revisions).
   Trade-off: a little more time for better quality. In practice it is usually 0 to 1 revisions.
3. **Explicit memory (`StoryState`), not replaying the chat history.** Each call rebuilds
   a small prompt from a plain object. Trade-off: a little extra wiring, in exchange for
   steady token cost across edits, no drift, and a state you can inspect.
4. **Safety is a hard rule.** `safety` and `age_appropriateness` have minimum scores that
   must be met. If the story still fails after all revisions, the app returns a safe
   fallback message instead of the story.
5. **Working within the fixed model.** `gpt-3.5-turbo` does not support strict structured
   output, so the code uses JSON mode plus a retry instead of switching to a newer model.

---

## Evaluation (the judge)
The judge scores 7 things from 1 to 10 and returns JSON: `age_appropriateness`,
`safety`, `arc_coherence`, `engagement`, `moral_delivery`, `pacing`, `faithfulness`,
plus `critical_issues` and `minor_suggestions`.

- **Score floors** live in [config.py](backend/agent/config.py). A draft is accepted when
  every score clears its floor. `safety` and `age_appropriateness` have the strictest floors.
- **Calibration:** the judge prompt includes a bad, a mediocre, and a good example with
  scores, so ordinary formulaic drafts land around 6 to 7 (not 8 to 9), and morals stated
  out loud lose points.
- **Metrics shown:** a score bar per dimension, the change in score from draft to revision
  (shown only when a revision improved it), and safety catches. All of it is saved per
  session in `backend/logs/<id>.json`.

## Tests
Logic tests with every model call mocked (no key or network needed). They cover the
revision loop, the one-revision-on-critical-issue rule, the safe fallback, and turn routing:
```bash
cd backend
python tests/test_pipeline.py       # or: python -m pytest tests/
```

---

## Limitations and next steps
- **Model limit.** `gpt-3.5-turbo` often narrates the moral even after a revision. The
  judge flags it but cannot always get it fixed. A stronger model would help.
- **Memory resets on restart.** Sessions live in memory, which is fine for a demo but
  lost when the server restarts. Moving to SQLite is a small change.
- **One judge pass, no human review loop.** There is no A/B test or offline
  story-quality benchmark yet.
- **No login or rate limiting** on the API.
- **Next:** add SQLite storage, a small set of test stories to score against, and a
  stronger model for the storyteller while keeping the judge cheap.
