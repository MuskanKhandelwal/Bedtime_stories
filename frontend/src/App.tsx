import { useEffect, useRef, useState } from "react";
import { createSession, streamMessage } from "./api";
import type { ChatMsg } from "./components/ChatMessage";
import ChatMessage from "./components/ChatMessage";
import Thinking from "./components/Thinking";
import Composer from "./components/Composer";
import Chips from "./components/Chips";

const THEME_SUGGESTIONS = [
  "🐉 A shy dragon who's afraid to breathe fire",
  "🦊 A calm bedtime story about a sleepy little fox",
  "🤝 Two friends who learn to share a magic paintbrush",
];

const FEEDBACK_SUGGESTIONS = ["Make it funnier", "A bit shorter", "Add more dialogue", "Add a new friend"];

let msgSeq = 0;
const nextId = () => `m${msgSeq++}`;

export default function App() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [steps, setSteps] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    createSession().then(setSessionId).catch(() => setSessionId("__error__"));
  }, []);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, steps]);

  async function send(text: string) {
    if (!sessionId || sessionId === "__error__" || busy) return;
    setMessages((m) => [...m, { id: nextId(), role: "user", text }]);
    setBusy(true);
    setSteps([]);

    await streamMessage(sessionId, text, {
      onStep: (message) => setSteps((s) => [...s, message]),
      onResult: (result) => {
        setMessages((m) => [...m, { id: nextId(), role: "assistant", result }]);
        setSteps([]);
        setBusy(false);
      },
      onError: (message) => {
        setMessages((m) => [...m, { id: nextId(), role: "error", text: `⚠️ ${message}` }]);
        setSteps([]);
        setBusy(false);
      },
    });
  }

  const hasStory = messages.some((m) => m.role === "assistant");
  const connecting = sessionId === null;
  const connectFailed = sessionId === "__error__";

  return (
    <div className="mx-auto flex h-screen max-w-3xl flex-col px-4">
      <header className="py-5 text-center">
        <h1 className="text-2xl font-semibold text-white">
          Bedtime <span className="text-fuchsia-400">Stories</span> 🌙
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          A safety-first bedtime-story agent · plans an arc, writes it, and a judge critiques &amp;
          revises before you see it
        </p>
      </header>

      <div ref={scrollRef} className="scroll-cozy flex-1 space-y-4 overflow-y-auto pb-4">
        {messages.length === 0 && !busy && (
          <div className="rounded-2xl border border-slate-700/50 bg-slate-800/30 p-5 text-sm text-slate-300">
            <p className="mb-3">
              Ask for any bedtime story (ages 5–10). After I tell it, you can request changes — I'll
              keep the same characters and arc. Try a suggestion below, or type your own idea.
            </p>
          </div>
        )}

        {messages.map((m) => (
          <ChatMessage key={m.id} msg={m} />
        ))}

        {busy && <Thinking steps={steps} />}
      </div>

      <div className="space-y-3 border-t border-slate-800 py-4">
        {connectFailed && (
          <p className="text-center text-xs text-rose-300">
            Couldn't reach the backend. Is it running on :8000?
          </p>
        )}

        {!hasStory ? (
          <Chips items={THEME_SUGGESTIONS} onPick={send} disabled={busy || connecting} variant="theme" />
        ) : (
          <Chips
            items={FEEDBACK_SUGGESTIONS}
            onPick={send}
            disabled={busy || connecting}
            variant="feedback"
          />
        )}

        <Composer
          onSend={send}
          disabled={busy || connecting || connectFailed}
          placeholder={
            connecting
              ? "Connecting…"
              : hasStory
                ? "Ask for a change, or request a new story…"
                : "e.g. a brave little turtle who learns to swim…"
          }
        />
      </div>
    </div>
  );
}
