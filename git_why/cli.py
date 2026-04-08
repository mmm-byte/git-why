"""Command-line interface for git-why."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Optional

import click

from git_why import __version__
from git_why.analyzer import GitAnalyzer, GitError
from git_why.config import GitWhyConfig
from git_why.formatter import OutputFormatter
from git_why.llm import LLMError, get_provider


_SUBCOMMANDS = ("file", "blame", "config", "version")


class GitWhyGroup(click.Group):
    """Custom group that resolves subcommands before consuming arguments."""

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        # If the first arg is a known subcommand, let Click handle it normally
        if args and args[0] in self.commands:
            return super().parse_args(ctx, args)
        return super().parse_args(ctx, args)


@click.group(cls=GitWhyGroup, invoke_without_command=True)
@click.argument("revision_range", required=False, default=None)
@click.option(
    "--repo",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Path to git repository (default: current directory).",
)
@click.option(
    "--provider",
    type=click.Choice(["ollama", "openai", "anthropic"], case_sensitive=False),
    default=None,
    help="LLM provider to use (default: ollama).",
)
@click.option("--model", default=None, help="Model name to use.")
@click.option(
    "--format",
    "output_format",
    type=click.Choice(["terminal", "markdown", "json"]),
    default=None,
    help="Output format (default: terminal).",
)
@click.option("--output", "-o", default=None, help="Save output to file.")
@click.option(
    "--max-diff",
    type=int,
    default=None,
    help="Maximum diff lines to analyze (default: 500).",
)
@click.option("--no-stream", is_flag=True, help="Disable streaming output.")
@click.option("--version", is_flag=True, help="Show version and exit.")
@click.pass_context
def main(
    ctx: click.Context,
    revision_range: Optional[str],
    repo: Optional[Path],
    provider: Optional[str],
    model: Optional[str],
    output_format: Optional[str],
    output: Optional[str],
    max_diff: Optional[int],
    no_stream: bool,
    version: bool,
) -> None:
    """Understand the reasoning behind code changes.

    \b
    Examples:
      git-why                     # Explain the last commit
      git-why HEAD~5..HEAD        # Explain last 5 commits
      git-why main..feature       # Explain branch changes
      git-why abc123              # Explain a specific commit
      git-why file src/main.py    # Explain changes to a file
      git-why blame src/app.py:42 # Explain why line 42 exists
    """
    if version:
        click.echo(f"git-why {__version__}")
        return

    # If a subcommand is being invoked, skip default behavior
    if ctx.invoked_subcommand is not None:
        return

    # Guard: if revision_range accidentally captured a subcommand name, dispatch it
    if revision_range in _SUBCOMMANDS:
        ctx.invoke(ctx.command.get_command(ctx, revision_range))
        return

    # Default: analyze a revision range
    if revision_range is None:
        revision_range = "HEAD~1..HEAD"
    elif ".." not in revision_range and not revision_range.startswith("blame:"):
        # Single commit reference — show that commit's changes
        revision_range = f"{revision_range}~1..{revision_range}"

    config = _build_config(repo, provider, model, output_format, max_diff)
    formatter = OutputFormatter(color=config.color, pager=config.pager)

    try:
        analyzer = GitAnalyzer(repo)
        context = analyzer.analyze_range(
            revision_range, max_diff_lines=config.max_diff_lines
        )

        llm = get_provider(config)

        if no_stream:
            formatter.print_info("Analyzing changes...")
            explanation = asyncio.run(llm.analyze(context, config))
        else:
            formatter.print_streaming_start(context)
            explanation = asyncio.run(_stream_analysis(llm, context, config, formatter))

        formatter.render_analysis(context, explanation, config.output_format, output)

    except (GitError, LLMError) as e:
        formatter.print_error(str(e))
        sys.exit(1)
    except KeyboardInterrupt:
        formatter.print_info("\nInterrupted.")
        sys.exit(130)


@main.command()
@click.argument("filepath")
@click.option("--range", "revision_range", default="HEAD~1..HEAD", help="Revision range.")
@click.option("--repo", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--provider", default=None)
@click.option("--model", default=None)
@click.option("--format", "output_format", default=None)
@click.option("--output", "-o", default=None)
@click.option("--max-diff", type=int, default=None)
def file(
    filepath: str,
    revision_range: str,
    repo: Optional[Path],
    provider: Optional[str],
    model: Optional[str],
    output_format: Optional[str],
    output: Optional[str],
    max_diff: Optional[int],
) -> None:
    """Explain changes to a specific file.

    \b
    Examples:
      git-why file src/main.py
      git-why file src/main.py --range main..feature
    """
    config = _build_config(repo, provider, model, output_format, max_diff)
    formatter = OutputFormatter(color=config.color)

    try:
        analyzer = GitAnalyzer(repo)
        context = analyzer.analyze_file(filepath, revision_range, config.max_diff_lines)

        llm = get_provider(config)
        formatter.print_info(f"Analyzing changes to {filepath}...")
        explanation = asyncio.run(llm.analyze(context, config))
        formatter.render_analysis(context, explanation, config.output_format, output)

    except (GitError, LLMError) as e:
        formatter.print_error(str(e))
        sys.exit(1)


@main.command()
@click.argument("target")
@click.option("--repo", type=click.Path(exists=True, path_type=Path), default=None)
@click.option("--provider", default=None)
@click.option("--model", default=None)
@click.option("--format", "output_format", default=None)
@click.option("--output", "-o", default=None)
def blame(
    target: str,
    repo: Optional[Path],
    provider: Optional[str],
    model: Optional[str],
    output_format: Optional[str],
    output: Optional[str],
) -> None:
    """Explain why specific lines exist using git blame.

    \b
    TARGET format: filepath:line or filepath:start-end

    \b
    Examples:
      git-why blame src/app.py:42
      git-why blame src/app.py:10-25
    """
    config = _build_config(repo, provider, model, output_format, None)
    formatter = OutputFormatter(color=config.color)

    try:
        filepath, line_spec = _parse_blame_target(target)
        line_start, line_end = _parse_line_range(line_spec)

        analyzer = GitAnalyzer(repo)
        context = analyzer.analyze_blame(filepath, line_start, line_end)

        llm = get_provider(config)
        formatter.print_info(f"Analyzing blame for {filepath}:{line_spec}...")
        explanation = asyncio.run(llm.analyze(context, config))
        formatter.render_analysis(context, explanation, config.output_format, output)

    except (GitError, LLMError, ValueError) as e:
        formatter.print_error(str(e))
        sys.exit(1)


@main.command()
def config() -> None:
    """Show current configuration."""
    cfg = GitWhyConfig.load()
    formatter = OutputFormatter(color=cfg.color)

    from rich.table import Table

    table = Table(title="git-why Configuration", border_style="dim")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="white")

    table.add_row("Provider", cfg.provider)
    table.add_row("Model", cfg.get_active_model())
    table.add_row("Ollama Host", cfg.ollama_host)
    table.add_row("Output Format", cfg.output_format)
    table.add_row("Max Diff Lines", str(cfg.max_diff_lines))
    table.add_row("Max Commits", str(cfg.max_commits))
    table.add_row("Color", str(cfg.color))
    table.add_row("OpenAI Key", "set" if cfg.openai_api_key else "not set")
    table.add_row("Anthropic Key", "set" if cfg.anthropic_api_key else "not set")

    formatter.console.print(table)


@main.command()
def version() -> None:
    """Show version information."""
    click.echo(f"git-why {__version__}")


# ── Helpers ──────────────────────────────────────────────────────────────


def _build_config(
    repo: Optional[Path],
    provider: Optional[str],
    model: Optional[str],
    output_format: Optional[str],
    max_diff: Optional[int],
) -> GitWhyConfig:
    """Build config from defaults + CLI overrides."""
    config = GitWhyConfig.load(repo)
    if provider:
        config.provider = provider
    if model:
        config.model = model
    if output_format:
        config.output_format = output_format
    if max_diff:
        config.max_diff_lines = max_diff
    return config


def _parse_blame_target(target: str) -> tuple[str, str]:
    """Parse 'filepath:line' or 'filepath:start-end'."""
    if ":" not in target:
        raise ValueError(
            f"Invalid blame target: '{target}'. "
            "Expected format: filepath:line or filepath:start-end"
        )
    filepath, line_spec = target.rsplit(":", 1)
    return filepath, line_spec


def _parse_line_range(line_spec: str) -> tuple[int, int]:
    """Parse a line spec like '42' or '10-25'."""
    if "-" in line_spec:
        parts = line_spec.split("-")
        return int(parts[0]), int(parts[1])
    line = int(line_spec)
    return line, line


async def _stream_analysis(
    llm: object, context: object, config: GitWhyConfig, formatter: OutputFormatter
) -> str:
    """Stream LLM output and collect the full response."""
    chunks: list[str] = []
    async for token in llm.stream(context, config):  # type: ignore[union-attr]
        formatter.console.print(token, end="", highlight=False)
        chunks.append(token)
    formatter.console.print()  # Final newline
    return "".join(chunks)
