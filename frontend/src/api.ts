// API client + shared types. Mirrors the FastAPI `_serialize` shape in backend/api.py.
// Requests go to /api/* which Vite proxies to the FastAPI server (see vite.config.ts).

const BASE = "/api";

export interface JudgeDTO {
  scores: Record<string, number>;
  reading_level_estimate: string;
  overall_pass: boolean;
  critical_issues: string[];
  minor_suggestions: string[];
  story_version: string;
}

export interface DraftDTO {
  label: string;
  story: string;
  judge: JudgeDTO;
}

export interface Metrics {
  revisions: number;
  safety_catches: number;
  first_draft_avg: number;
  final_avg: number;
  score_delta: number;
}

export interface Classification {
  category: string;
  age_sub_band: string;
  tone: string;
  strategy_notes?: string;
}

export interface TurnResult {
  intent: "new" | "edit";
  final_story: string;
  stopped_reason: string;
  classification: Classification | null;
  outline: Record<string, unknown> | null;
  drafts: DraftDTO[];
  metrics: Metrics;
}

export async function createSession(): Promise<string> {
  const res = await fetch(`${BASE}/session`, { method: "POST" });
  if (!res.ok) throw new Error(`createSession failed: ${res.status}`);
  const data = await res.json();
  return data.session_id as string;
}

interface StreamHandlers {
  onStep: (message: string) => void;
  onResult: (result: TurnResult) => void;
  onError: (message: string) => void;
}

/**
 * Send a message and consume the SSE stream. Each "step" event is a live
 * pipeline stage (Classifying…, Planning…, Judging…); the terminal "result"
 * event carries the finished TurnResult.
 */
export async function streamMessage(
  sessionId: string,
  message: string,
  handlers: StreamHandlers
): Promise<void> {
  const res = await fetch(`${BASE}/session/${sessionId}/message/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  if (!res.ok || !res.body) {
    handlers.onError(`Request failed: ${res.status}`);
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  // SSE frames are separated by a blank line; each frame is `data: <json>`.
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, sep).trim();
      buffer = buffer.slice(sep + 2);
      if (!frame.startsWith("data:")) continue;

      const payload = JSON.parse(frame.slice(5).trim());
      if (payload.type === "step") handlers.onStep(payload.payload as string);
      else if (payload.type === "result") handlers.onResult(payload.payload as TurnResult);
      else if (payload.type === "error") handlers.onError(payload.payload as string);
    }
  }
}
