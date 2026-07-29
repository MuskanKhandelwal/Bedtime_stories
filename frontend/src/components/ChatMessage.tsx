import type { TurnResult } from "../api";
import AgentTrace from "./AgentTrace";

export interface ChatMsg {
  id: string;
  role: "user" | "assistant" | "error";
  text?: string; // user text or error text
  result?: TurnResult; // assistant turn payload
}

function Story({ text }: { text: string }) {
  // Preserve paragraph breaks from the model output.
  return (
    <div className="space-y-2 leading-relaxed">
      {text.split(/\n{2,}/).map((para, i) => (
        <p key={i}>{para}</p>
      ))}
    </div>
  );
}

export default function ChatMessage({ msg }: { msg: ChatMsg }) {
  if (msg.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[80%] rounded-2xl rounded-br-sm bg-indigo-500/90 px-4 py-2 text-sm text-white shadow">
          {msg.text}
        </div>
      </div>
    );
  }

  if (msg.role === "error") {
    return (
      <div className="flex justify-start">
        <div className="max-w-[80%] rounded-2xl bg-rose-500/20 px-4 py-2 text-sm text-rose-200 ring-1 ring-rose-500/40">
          {msg.text}
        </div>
      </div>
    );
  }

  const result = msg.result!;
  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-slate-800/70 px-4 py-3 text-sm text-slate-100 shadow ring-1 ring-slate-700/60">
        {result.intent === "edit" && (
          <p className="mb-1 text-[11px] uppercase tracking-wide text-fuchsia-300/80">
            revised with your feedback
          </p>
        )}
        <Story text={result.final_story} />
        <AgentTrace result={result} />
      </div>
    </div>
  );
}
