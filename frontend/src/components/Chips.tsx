interface Props {
  items: string[];
  onPick: (text: string) => void;
  disabled: boolean;
  variant?: "theme" | "feedback";
}

// Reusable pill row: story-theme suggestions above the composer, and quick
// feedback edits under the latest story. They're just shortcuts — the user can
// always type anything in the composer instead.
export default function Chips({ items, onPick, disabled, variant = "theme" }: Props) {
  const base =
    variant === "theme"
      ? "border-indigo-400/40 bg-indigo-500/10 text-indigo-100 hover:bg-indigo-500/25"
      : "border-fuchsia-400/40 bg-fuchsia-500/10 text-fuchsia-100 hover:bg-fuchsia-500/25";
  return (
    <div className="flex flex-wrap gap-2">
      {items.map((item) => (
        <button
          key={item}
          onClick={() => onPick(item)}
          disabled={disabled}
          className={`rounded-full border px-3 py-1 text-xs transition disabled:cursor-not-allowed disabled:opacity-40 ${base}`}
        >
          {item}
        </button>
      ))}
    </div>
  );
}
