import type { JudgeDTO } from "../api";

// Hard-gate dimensions get a shield marker; these mirror config.HARD_GATES.
const HARD_GATES = new Set(["safety", "age_appropriateness"]);

function barColor(score: number): string {
  if (score >= 8) return "bg-emerald-400";
  if (score >= 6) return "bg-amber-400";
  return "bg-rose-400";
}

function label(dim: string): string {
  return dim.replace(/_/g, " ");
}

export default function JudgeScores({ judge }: { judge: JudgeDTO }) {
  return (
    <div className="space-y-2">
      {Object.entries(judge.scores).map(([dim, score]) => (
        <div key={dim} className="flex items-center gap-3 text-xs">
          <span className="w-36 shrink-0 text-slate-300">
            {HARD_GATES.has(dim) && <span title="hard safety gate">🛡️ </span>}
            {label(dim)}
          </span>
          <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-700/60">
            <div
              className={`h-full rounded-full ${barColor(score)}`}
              style={{ width: `${score * 10}%` }}
            />
          </div>
          <span className="w-8 shrink-0 text-right tabular-nums text-slate-200">{score}</span>
        </div>
      ))}

      {judge.critical_issues.length > 0 && (
        <div className="pt-1">
          <p className="text-xs font-semibold text-rose-300">Critical fixes:</p>
          <ul className="ml-4 list-disc text-xs text-rose-200/90">
            {judge.critical_issues.map((i, idx) => (
              <li key={idx}>{i}</li>
            ))}
          </ul>
        </div>
      )}
      {judge.minor_suggestions.length > 0 && (
        <div className="pt-1">
          <p className="text-xs font-semibold text-amber-300/90">Minor suggestions:</p>
          <ul className="ml-4 list-disc text-xs text-amber-100/80">
            {judge.minor_suggestions.map((s, idx) => (
              <li key={idx}>{s}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
