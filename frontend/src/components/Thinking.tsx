// Live pipeline progress. Steps stream in from the SSE endpoint (on_step in the
// backend pipeline), so this shows the agent's real stages, not a fake spinner.
export default function Thinking({ steps }: { steps: string[] }) {
  const current = steps[steps.length - 1] ?? "Thinking…";
  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] rounded-2xl rounded-bl-sm bg-slate-800/50 px-4 py-3 text-sm text-slate-300 ring-1 ring-slate-700/50">
        <div className="flex items-center gap-2">
          <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-fuchsia-400" />
          <span>{current}</span>
        </div>
        {steps.length > 1 && (
          <ul className="mt-2 space-y-0.5 text-[11px] text-slate-500">
            {steps.slice(0, -1).map((s, i) => (
              <li key={i}>✓ {s}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
