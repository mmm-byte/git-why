"""Output formatting — Rich terminal, Markdown, JSON."""

from __future__ import annotations

import json
from typing import Optional

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

from git_why.analyzer import AnalysisContext

# Custom theme for git-why output
GIT_WHY_THEME = Theme(
    {
        "info": "cyan",
        "success": "green",
        "warning": "yellow",
        "error": "red bold",
        "commit.sha": "yellow",
        "commit.author": "blue",
        "commit.date": "dim",
        "file.added": "green",
        "file.modified": "yellow",
        "file.deleted": "red",
        "header": "bold magenta",
    }
)


class OutputFormatter:
    """Formats analysis results for display."""

    def __init__(self, color: bool = True, pager: bool = False) -> None:
        self.console = Console(theme=GIT_WHY_THEME, force_terminal=color)
        self.use_pager = pager

    def render_analysis(
        self,
        context: AnalysisContext,
        explanation: str,
        output_format: str = "terminal",
        output_file: Optional[str] = None,
    ) -> str:
        """Render the full analysis output.

        Returns the formatted string (also prints to console for terminal format).
        """
        if output_format == "json":
            return self._render_json(context, explanation, output_file)
        elif output_format == "markdown":
            return self._render_markdown(context, explanation, output_file)
        else:
            return self._render_terminal(context, explanation)

    def _render_terminal(self, context: AnalysisContext, explanation: str) -> str:
        """Rich terminal output with panels and tables."""
        # Header
        self.console.print()
        self.console.print(
            Panel(
                Text(f"git-why {context.range_description}", style="bold white"),
                title="[header]Analysis[/header]",
                border_style="magenta",
                padding=(0, 2),
            )
        )

        # Commit summary table
        if context.commits:
            table = Table(
                title="Commits",
                show_header=True,
                header_style="bold cyan",
                border_style="dim",
                padding=(0, 1),
            )
            table.add_column("SHA", style="commit.sha", width=8)
            table.add_column("Author", style="commit.author", width=20)
            table.add_column("Message", min_width=40)
            table.add_column("Files", justify="right", width=6)

            for commit in context.commits[:20]:  # Cap display at 20
                table.add_row(
                    commit.short_sha,
                    commit.author,
                    commit.subject[:80],
                    str(len(commit.files)),
                )

            self.console.print(table)
            self.console.print()

        # Stats
        if context.stats:
            self.console.print(
                Panel(
                    context.stats,
                    title="[info]File Changes[/info]",
                    border_style="cyan",
                    padding=(0, 2),
                )
            )
            self.console.print()

        # The main explanation
        self.console.print(
            Panel(
                Markdown(explanation),
                title="[header]Why These Changes?[/header]",
                border_style="magenta",
                padding=(1, 2),
            )
        )
        self.console.print()

        return explanation

    def _render_markdown(
        self, context: AnalysisContext, explanation: str, output_file: Optional[str]
    ) -> str:
        """Markdown output for piping or saving."""
        parts = [
            f"# git-why: {context.range_description}\n",
        ]

        # Commits section
        if context.commits:
            parts.append("## Commits\n")
            parts.append("| SHA | Author | Message | Files |")
            parts.append("|-----|--------|---------|-------|")
            for commit in context.commits[:50]:
                parts.append(
                    f"| `{commit.short_sha}` | {commit.author} "
                    f"| {commit.subject[:60]} | {len(commit.files)} |"
                )
            parts.append("")

        # Stats
        if context.stats:
            parts.append("## File Changes\n")
            parts.append(f"```\n{context.stats}\n```\n")

        # Explanation
        parts.append("## Analysis\n")
        parts.append(explanation)
        parts.append("")

        output = "\n".join(parts)

        if output_file:
            with open(output_file, "w") as f:
                f.write(output)
            self.console.print(f"[success]Saved to {output_file}[/success]")
        else:
            print(output)

        return output

    def _render_json(
        self, context: AnalysisContext, explanation: str, output_file: Optional[str]
    ) -> str:
        """JSON output for programmatic consumption."""
        data = {
            "range": context.range_description,
            "repo": str(context.repo_path),
            "commits": [
                {
                    "sha": c.sha,
                    "short_sha": c.short_sha,
                    "author": c.author,
                    "date": c.date,
                    "message": c.message,
                    "files": [
                        {
                            "path": f.path,
                            "status": f.status,
                            "additions": f.additions,
                            "deletions": f.deletions,
                        }
                        for f in c.files
                    ],
                }
                for c in context.commits
            ],
            "stats": context.stats,
            "explanation": explanation,
        }

        output = json.dumps(data, indent=2)

        if output_file:
            with open(output_file, "w") as f:
                f.write(output)
            self.console.print(f"[success]Saved to {output_file}[/success]")
        else:
            print(output)

        return output

    def print_error(self, message: str) -> None:
        """Print an error message."""
        self.console.print(f"[error]Error:[/error] {message}")

    def print_info(self, message: str) -> None:
        """Print an informational message."""
        self.console.print(f"[info]{message}[/info]")

    def print_streaming_start(self, context: AnalysisContext) -> None:
        """Print the header before streaming begins."""
        self.console.print()
        self.console.print(
            Panel(
                Text(f"git-why {context.range_description}", style="bold white"),
                title="[header]Analysis[/header]",
                border_style="magenta",
                padding=(0, 2),
            )
        )
        if context.commits:
            self.print_info(
                f"Analyzing {len(context.commits)} commit(s) "
                f"across {sum(len(c.files) for c in context.commits)} file(s)..."
            )
        self.console.print()
