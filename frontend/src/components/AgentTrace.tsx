import { useState } from "react";
import type { TurnResult } from "../api";
import JudgeScores from "./JudgeScores";

// Renders one field of the planned outline (handles nested character lists).
function OutlineField({ label, value }: { label: string; value: unknown }) {
  let text: string;
  if (Array.isArray(value)) {
    text = value
      .map((v) => (typeof v === "object" && v ? Object.values(v).join(" — ") : String(v)))
      .join("; ");
  } else {
    text = String(value);
  }
  return (
    <div className="grid grid-cols-[7rem_1fr] gap-2 text-xs">
      <span className="capitalize text-slate-400">{label.replace(/_/g, " ")}</span>
      <span className="text-slate-200">{text}</span>
    </div>
  );
}

/**
 * The "show your work" panel: classification, the planned outline, and every
 * draft with its judge scores. Collapsed by default so the story stays the star.
 */
export default function AgentTrace({ result }: { result: TurnResult }) {
  const [open, setOpen] = useState(false);
  const m = result.metrics;

  // Only surface footer notes when something actually noteworthy happened -
  // no "safety catches: 0 · stopped: passed" vanity lines.
  const notes: string[] = [];
  if (m.safety_catches > 0)
    notes.push(`${m.safety_catches} safety catch${m.safety_catches === 1 ? "" : "es"}`);
  if (result.stopped_reason === "safety_fallback") notes.push("returned a safe fallback");
  else if (result.stopped_reason === "max_revisions") notes.push("hit the revision limit");

  return (
    <div className="mt-3 rounded-xl border border-slate-700/60 bg-slate-900/40">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-3 py-2 text-xs text-slate-300 hover:text-white"
      >
        <span className="font-medium">🔍 How the agent thought</span>
        <span className="flex items-center gap-3 text-slate-400">
          {m.revisions > 0 && (
            <span>
              {m.revisions} revision{m.revisions === 1 ? "" : "s"}
              {m.score_delta > 0 && (
                <span className="text-emerald-400">
                  {" "}· improved {m.first_draft_avg} → {m.final_avg}
                </span>
              )}
            </span>
          )}
          <span>{open ? "▲" : "▼"}</span>
        </span>
      </button>

      {open && (
        <div className="space-y-4 border-t border-slate-700/60 px-3 py-3">
          {result.classification && (
            <div className="flex flex-wrap gap-2 text-xs">
              {(["category", "age_sub_band", "tone"] as const).map((k) => (
                <span key={k} className="rounded-full bg-indigo-500/15 px-2 py-0.5 text-indigo-200">
                  {k.replace(/_/g, " ")}: {result.classification![k]}
                </span>
              ))}
            </div>
          )}

          {result.outline && (
            <div>
              <p className="mb-1 text-xs font-semibold text-slate-300">Planned outline</p>
              <div className="space-y-1 rounded-lg bg-slate-800/40 p-2">
                {Object.entries(result.outline).map(([k, v]) => (
                  <OutlineField key={k} label={k} value={v} />
                ))}
              </div>
            </div>
          )}

          <div className="space-y-3">
            {result.drafts.map((d, idx) => (
              <div key={idx} className="rounded-lg bg-slate-800/40 p-2">
                <p className="mb-2 text-xs font-semibold text-slate-300">
                  {d.label}{" "}
                  <span className={d.judge.overall_pass ? "text-emerald-400" : "text-amber-400"}>
                    ({d.judge.overall_pass ? "passed" : "needs work"})
                  </span>
                </p>
                <JudgeScores judge={d.judge} />
              </div>
            ))}
          </div>

          {notes.length > 0 && (
            <p className="text-[11px] text-slate-500">{notes.join(" · ")}</p>
          )}
        </div>
      )}
    </div>
  );
}
