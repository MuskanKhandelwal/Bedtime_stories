"""Bedtime Stories CLI.

An interactive, multi-turn bedtime-story agent. It doesn't just print a story -
it shows its work: the request classification, the planned outline, every draft
with the judge's rubric scores, and the revisions the critic loop triggered.
That transparency is the point: you can see *why* the final story is good.

Run:  python main.py
Quit: type "quit", "exit", or press Enter on an empty prompt.
"""

from __future__ import annotations

import os
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.json import JSON
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table

from agent import StoryState, TurnResult, handle_turn
from agent.pipeline import DraftRecord
from agent.session import new_session_id

console = Console()

THEME_SUGGESTIONS = [
    "A shy dragon who's afraid to breathe fire",
    "A calm bedtime story about a sleepy little fox",
    "Two friends who learn to share a magic paintbrush",
]


def render_classification(cls: dict) -> None:
    console.print(
        f"[dim]Classified as[/dim] [bold]{cls['category']}[/bold] "
        f"[dim]| age band[/dim] [bold]{cls['age_sub_band']}[/bold] "
        f"[dim]| tone[/dim] [bold]{cls['tone']}[/bold]"
    )


def render_outline(outline: dict) -> None:
    console.print(Panel(JSON.from_data(outline), title="Planned outline", border_style="cyan"))


def render_draft(draft: DraftRecord) -> None:
    j = draft.judge
    table = Table(title=f"{draft.label} — judge scores ({j.summary_line()})", title_justify="left")
    table.add_column("Dimension")
    table.add_column("Score", justify="right")
    for dim, score in j.scores.items():
        color = "green" if score >= 8 else "yellow" if score >= 6 else "red"
        table.add_row(dim, f"[{color}]{score}/10[/{color}]")
    console.print(table)

    if j.critical_issues:
        console.print("[red bold]Critical issues the judge flagged:[/red bold]")
        for issue in j.critical_issues:
            console.print(f"  [red]•[/red] {issue}")
    if j.minor_suggestions:
        console.print("[yellow]Minor suggestions:[/yellow]")
        for s in j.minor_suggestions:
            console.print(f"  [yellow]•[/yellow] {s}")


def render_result(result: TurnResult) -> None:
    if result.classification:
        render_classification(result.classification)
    if result.intent == "new" and result.outline:
        render_outline(result.outline)

    for draft in result.drafts:
        console.print()
        render_draft(draft)

    console.print()
    console.print(Panel(result.final_story, title="✨ Your story", border_style="magenta"))

    m = result.metrics()
    console.print(
        f"[dim]revisions: {m['revisions']}  |  safety catches: {m['safety_catches']}  |  "
        f"first-draft avg: {m['first_draft_avg']}  ->  final avg: {m['final_avg']}  "
        f"(Δ {m['score_delta']:+})  |  stopped: {result.stopped_reason}[/dim]"
    )


def main() -> None:
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        console.print("[red]OPENAI_API_KEY is not set.[/red] Copy .env.example to .env and add your key.")
        sys.exit(1)

    state = StoryState(session_id=new_session_id(), original_request="")

    console.print(Rule("[bold magenta]Bedtime Stories[/bold magenta] — a safety-first bedtime-story agent"))
    console.print("Try one of these, or type your own idea:")
    for i, s in enumerate(THEME_SUGGESTIONS, 1):
        console.print(f"  [cyan]{i}.[/cyan] {s}")
    console.print("[dim](After a story you can ask for changes, request a new story, or quit.)[/dim]\n")

    while True:
        try:
            user_input = console.input("[bold green]You:[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_input or user_input.lower() in {"quit", "exit"}:
            break

        # Let the user pick a suggestion by number.
        if user_input in {"1", "2", "3"}:
            user_input = THEME_SUGGESTIONS[int(user_input) - 1]
            console.print(f"[dim]-> {user_input}[/dim]")

        try:
            with console.status("[dim]thinking…[/dim]") as status:
                result = handle_turn(state, user_input, on_step=lambda m: status.update(f"[dim]{m}[/dim]"))
        except Exception as exc:  # keep the session alive on a transient API error
            console.print(f"[red]Something went wrong:[/red] {exc}")
            continue

        console.print()
        render_result(result)
        console.print(f"[dim]full decision trail saved to logs/{state.session_id}.json[/dim]\n")

    console.print("\n[magenta]Sweet dreams! 🌙[/magenta]")


if __name__ == "__main__":
    main()
