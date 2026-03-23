from __future__ import annotations

from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

console = Console()


def _get_config(project_root: Path):
    from skilmd.config import load_config
    return load_config(project_root)


def _build_snapshot(config, project_root: Path):
    from skilmd.parser import scan_codebase
    from skilmd.models import CodebaseSnapshot

    console.print("[dim]Scanning codebase...[/dim]")
    files, entry_points, build_files, test_files = scan_codebase(
        project_root=project_root,
        include_paths=config.include_paths,
        exclude_paths=config.exclude_paths,
        language=config.language,
        max_file_size_kb=config.max_file_size_kb,
    )

    return CodebaseSnapshot(
        project_name=config.project_name or project_root.name,
        language=config.language,
        files=files,
        entry_points=entry_points,
        build_files=build_files,
        test_files=test_files,
    )


@click.group()
@click.version_option("0.1.0", prog_name="skilmd")
def main():
    """skilmd — Living SKILL.md generator for AI coding agents."""
    pass


@main.command()
@click.option("--project-root", default=".", help="Path to project root")
@click.option("--git-hook", is_flag=True, default=False, help="Install post-commit git hook")
def init(project_root: str, git_hook: bool):
    """Initialize skilmd config in the current project."""
    root = Path(project_root).resolve()
    from skilmd.config import write_default_config, CONFIG_FILE
    from skilmd.hooks import install_git_hook

    config_path = write_default_config(root)
    console.print(Panel(
        f"[green]✓[/green] Created [bold]{CONFIG_FILE}[/bold] in {root}\n\n"
        "Edit the config to set your model provider and API key env var.\n"
        "Then run [bold]skilmd --synthesis[/bold] to generate your SKILL.md.",
        title="skilmd init",
        border_style="green",
    ))

    if git_hook:
        if install_git_hook(root):
            console.print("[green]✓[/green] Git post-commit hook installed.")
        else:
            console.print("[yellow]![/yellow] Could not install git hook — is this a git repo?")


@main.command("synthesis")
@click.option("--project-root", default=".", help="Path to project root")
@click.option("--output", default=None, help="Output file path (default: SKILL.md in project root)")
def synthesis(project_root: str, output: str | None):
    """Full codebase synthesis — generate SKILL.md from scratch."""
    root = Path(project_root).resolve()
    config = _get_config(root)

    output_path = Path(output) if output else root / config.output_file

    from skilmd.models.llm import build_client
    from skilmd.generators import generate_skill_md

    try:
        client = build_client(
            provider=config.synthesis_provider,
            model=config.synthesis_model,
            api_key_env=config.synthesis_api_key_env,
        )
    except EnvironmentError as e:
        console.print(f"[red]✗ {e}[/red]")
        raise SystemExit(1)

    snapshot = _build_snapshot(config, root)

    console.print(f"[dim]Found {len(snapshot.files)} source files[/dim]")
    console.print(f"[dim]Language: {snapshot.language}[/dim]")
    console.print(f"[dim]Using {config.synthesis_provider} / {config.synthesis_model}[/dim]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Generating SKILL.md...", total=None)
        skill_md = generate_skill_md(snapshot, client)
        progress.update(task, completed=True)

    output_path.write_text(skill_md, encoding="utf-8")
    console.print(Panel(
        f"[green]✓[/green] SKILL.md written to [bold]{output_path}[/bold]\n\n"
        f"[dim]{len(skill_md.splitlines())} lines generated[/dim]",
        title="synthesis complete",
        border_style="green",
    ))


@main.command("inc")
@click.option("--diff", required=True, help="Path to the diff/patch file")
@click.option("--project-root", default=".", help="Path to project root")
@click.option("--skill-file", default=None, help="Path to existing SKILL.md (default: project root/SKILL.md)")
def inc(diff: str, project_root: str, skill_file: str | None):
    """Incremental update — update SKILL.md from a patch diff."""
    root = Path(project_root).resolve()
    diff_path = Path(diff).resolve()
    config = _get_config(root)

    skill_path = Path(skill_file) if skill_file else root / config.output_file

    if not diff_path.exists():
        console.print(f"[red]✗ Diff file not found: {diff_path}[/red]")
        raise SystemExit(1)

    if not skill_path.exists():
        console.print(
            f"[red]✗ SKILL.md not found at {skill_path}[/red]\n"
            "Run [bold]skilmd synthesis[/bold] first to generate the initial SKILL.md."
        )
        raise SystemExit(1)

    from skilmd.parser.diff_parser import load_diff_file, parse_diff
    from skilmd.models.llm import build_client
    from skilmd.generators import update_skill_md

    diff_content = load_diff_file(diff_path)
    diff_signal = parse_diff(diff_content)
    current_skill_md = skill_path.read_text(encoding="utf-8")

    console.print(f"[dim]Modified files: {', '.join(diff_signal.modified_files) or 'none'}[/dim]")
    console.print(f"[dim]Added symbols: {', '.join(diff_signal.added_symbols) or 'none'}[/dim]")
    console.print(f"[dim]Removed symbols: {', '.join(diff_signal.removed_symbols) or 'none'}[/dim]")
    console.print(f"[dim]Affected sections: {', '.join(diff_signal.affected_sections) or 'none'}[/dim]")
    console.print(f"[dim]Using {config.inc_provider} / {config.inc_model}[/dim]")

    try:
        client = build_client(
            provider=config.inc_provider,
            model=config.inc_model,
            api_key_env=config.inc_api_key_env,
        )
    except EnvironmentError as e:
        console.print(f"[red]✗ {e}[/red]")
        raise SystemExit(1)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Updating SKILL.md...", total=None)
        updated = update_skill_md(current_skill_md, diff_signal, client)
        progress.update(task, completed=True)

    skill_path.write_text(updated, encoding="utf-8")
    console.print(Panel(
        f"[green]✓[/green] SKILL.md updated at [bold]{skill_path}[/bold]",
        title="incremental update complete",
        border_style="green",
    ))


@main.command("verify")
@click.option("--project-root", default=".", help="Path to project root")
@click.option("--skill-file", default=None, help="Path to SKILL.md to verify")
def verify(project_root: str, skill_file: str | None):
    """Verify SKILL.md against actual codebase — find stale or hallucinated claims."""
    root = Path(project_root).resolve()
    config = _get_config(root)
    skill_path = Path(skill_file) if skill_file else root / config.output_file

    if not skill_path.exists():
        console.print(f"[red]✗ SKILL.md not found at {skill_path}[/red]")
        raise SystemExit(1)

    from skilmd.models.llm import build_client
    from skilmd.generators import verify_skill_md

    snapshot = _build_snapshot(config, root)
    skill_md = skill_path.read_text(encoding="utf-8")

    try:
        client = build_client(
            provider=config.synthesis_provider,
            model=config.synthesis_model,
            api_key_env=config.synthesis_api_key_env,
        )
    except EnvironmentError as e:
        console.print(f"[red]✗ {e}[/red]")
        raise SystemExit(1)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Verifying SKILL.md...", total=None)
        result = verify_skill_md(skill_md, snapshot, client)
        progress.update(task, completed=True)

    # Display results
    table = Table(title="SKILL.md Verification Report")
    table.add_column("Status", style="bold")
    table.add_column("Claims", style="white")

    valid = result.get("valid", [])
    stale = result.get("stale", [])
    hallucinated = result.get("hallucinated", [])

    for item in valid:
        table.add_row("[green]✓ valid[/green]", str(item))
    for item in stale:
        table.add_row("[yellow]~ stale[/yellow]", str(item))
    for item in hallucinated:
        table.add_row("[red]✗ hallucinated[/red]", str(item))

    console.print(table)
    console.print(
        f"\n[green]{len(valid)} valid[/green] · "
        f"[yellow]{len(stale)} stale[/yellow] · "
        f"[red]{len(hallucinated)} hallucinated[/red]"
    )

    if hallucinated or stale:
        console.print("\n[dim]Run [bold]skilmd synthesis[/bold] to regenerate from scratch.[/dim]")


if __name__ == "__main__":
    main()
