import json, csv, textwrap
from pathlib import Path
import yaml
import questionary as q
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import track
from rich import box

from engine.scorer import Scorer
from engine.roadmap import build_roadmap
from exports.matrix_export import export_compliance_matrices

ROOT = Path(__file__).parent
console = Console()

def safe_load_yaml(p: Path):
    if not p.exists():
        return {}
    with open(p, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)
        return data or {}
    
def pick_scale(prompt: str) -> float:
    choice = q.select(
        message = f"{prompt}",
        choices=[
            q.Choice("1 = Yes", 1.0),
            q.Choice("0.5 = Partial", 0.5),
            q.Choice("0 = No", 0.0),
            q.Choice("Go back / edit previous", "BACK"),
        ],
        instruction = "Use ↑/↓ then Enter",
        pointer="➤",
        qmark="?",
    ).ask()
    return choice

def run_interview(model, questions) -> dict:
    answers= {}

    console.print(
        Panel.fit(
            "[bold cyan]OWASP SAMM Interactive Assessment Wizard[/bold cyan]\n"
            "[dim] Answer the following questions to assess your organization's software security maturity.[/dim]",
            border_style="cyan",
        )
    )

    for practice, streams in questions.get("questions", {}).items():
        console.rule(f"[bold magenta]{practice}[/]")
        answers.setdefault(practice, {})

        for stream, levels in streams.items():
            console.print(Panel.fit(f"[bold yellow]{stream}[/]", border_style="yellow"))
            answers[practice].setdefault(stream, {})

            # ensure numeric sort of level keys like "1", "2", "3"
            for lvl in sorted(levels.keys(), key=lambda x: int(x)):
                console.print(f"[bold green]Level {lvl}[/]")

                prompts = levels[lvl].get('prompts', [])
                # handle empty level definition gracefully
                if not prompts:
                    prompts = [f"No questions defined for {practice} / {stream} / Level {lvl}. Mark as Not Applicable."]

                criteria_scores: list[float] = []
                crit_idx = 0

                while crit_idx < len(prompts):
                    ptxt = prompts[crit_idx]
                    choice = pick_scale(ptxt)
                    if choice is None:
                        console.print("[red]Aborted by user.[/red]")
                        exit(1)
                    if choice == "BACK":
                        if crit_idx > 0:
                            # go back one prompt in this level
                            crit_idx -= 1
                            if criteria_scores:
                                criteria_scores.pop()
                        else:
                            console.print("[yellow]Already at the first question of this level.[/yellow]")
                        continue

                    # Normal Selection: record and advance
                    criteria_scores.append(float(choice))
                    crit_idx += 1

                # Save answers for this level (keep level key as the original string)
                answers[practice][stream][lvl] = criteria_scores
    return answers

def print_scores_table(scores: dict):
    table = Table(title="Practice Scores", box=box.HEAVY_EDGE, expand=True)
    table.add_column("Practice", style="bold")
    table.add_column("Score (0–3)", justify="right")
    for practice, score in sorted(scores.items()):
        bar = "█" * int(score * 4)  # crude bar: 0..12 blocks
        table.add_row(practice, f"{score:.2f}  {bar}")
    console.print(table)

def print_roadmap_table(roadmap: list[dict]):
    if not roadmap:
        console.print(Panel.fit("🎉 No gaps—targets met!", border_style="green"))
        return
    table = Table(title="Prioritized Roadmap", box=box.SQUARE, expand=True)
    table.add_column("Priority")
    table.add_column("Practice")
    table.add_column("Current → Target", justify="center")
    table.add_column("Gap", justify="right")
    table.add_column("Owner")
    table.add_column("Next Steps")
    for item in roadmap:
        table.add_row(
            "[red]High[/red]" if item["priority"] == "High" else "[yellow]Medium[/yellow]",
            item["practice"],
            f'{item["current"]} → {item["target"]}',
            f'{item.get("gap", item["target"]-item["current"]):.2f}',
            item["owner"],
            item["next_steps"],
        )
    console.print(table)

def main():
    model = safe_load_yaml(ROOT / "model" / "samm_v2_1.yaml")
    questions = safe_load_yaml(ROOT / "questions" / "default.yaml")
    org = safe_load_yaml(ROOT / "config" / "org.yaml")
    mappings_y = safe_load_yaml(ROOT / "data" / "mappings.yaml")
    compliance_map = (mappings_y or {}). get("mappings", {})

    org_name = (org.get("org") or {}).get("name") if isinstance(org.get("org"), dict) else org.get("org", {}).get("name")
    if org_name: 
        console.print(Panel.fit(f"Assessing: [bold]{org_name}[/]", border_style="blue"))

    captured = run_interview(model, questions)

    scorer = Scorer(model)
    practice_scores, details = {}, {}
    # show progress bar while scoring
    for practice in track(captured.keys(), description="Scoring…"):
        s, d = scorer.practice_score(practice, captured[practice])
        practice_scores[practice] = s
        details[practice] = d

    # map targets/owners
    targets_map, owners_map = {}, {}
    for func, plist in model["functions"].items():
        for p in plist:
            tgt = org.get("targets", {}).get(func, {}).get(p)
            if tgt is not None:
                targets_map[p] = int(tgt)
            owner = org.get("owners", {}).get(f"{func}.{p}") or org.get("owners", {}).get(p)
            if owner:
                owners_map[p] = owner

    # Build roadmap WITH compliance mappings
    roadmap = build_roadmap(practice_scores, targets_map, owners_map, mappings=compliance_map)

    Path("outputs").mkdir(exist_ok=True)
    (Path("outputs") / "scores.json").write_text(
        json.dumps({"scores": practice_scores, "details": details}, indent=2), encoding="utf-8"
    )
    with open("outputs/roadmap.csv", "w", newline="", encoding="utf-8") as cf:
        w = csv.DictWriter(cf, fieldnames=["practice","current","target","owner","priority","gap","next_steps"])
        w.writeheader(); w.writerows(roadmap)

    console.print(Panel.fit("✅ Results saved to [bold]outputs/scores.json[/bold] and [bold]outputs/roadmap.csv[/bold].",
                            border_style="green"))
    print_scores_table(practice_scores)
    print_roadmap_table(roadmap)

    # After building 'roadmap' and writing outputs...
    export_compliance_matrices(
        practice_scores=practice_scores,
        targets_map=targets_map,
        mappings=compliance_map,
        outdir=Path("outputs"),
    )
    console.print(Panel.fit(
        "Compliance matrices written: [bold]outputs/matrix_current.csv[/] and "
        "[bold]outputs/matrix_gap_to_target.csv[/].",
        border_style="blue"
    ))

    # Cadence reminder
    cad = org.get("cadence", {}) or {}
    if cad:
        console.print(Panel.fit(
            f"Cadence — Assessment: [bold]{cad.get('assessment','annual')}[/], "
            f"KPI review: [bold]{cad.get('kpi_review','quarterly')}[/], "
            f"Reporting: [bold]{cad.get('reporting','executive')}[/].",
            border_style="cyan"
        ))

if __name__ == "__main__":
    main()