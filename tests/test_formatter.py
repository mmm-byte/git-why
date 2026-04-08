"""Tests for output formatting."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from git_why.analyzer import AnalysisContext, CommitInfo, FileChange
from git_why.formatter import OutputFormatter


@pytest.fixture
def sample_context() -> AnalysisContext:
    return AnalysisContext(
        commits=[
            CommitInfo(
                sha="abc123def456789",
                short_sha="abc123d",
                author="Test Author",
                date="2026-04-08",
                message="Refactor authentication module",
                files=[
                    FileChange(path="src/auth.py", status="M", additions=15, deletions=3),
                ],
            ),
            CommitInfo(
                sha="def456abc789012",
                short_sha="def456a",
                author="Another Dev",
                date="2026-04-07",
                message="Add rate limiting to API endpoints",
                files=[
                    FileChange(path="src/api.py", status="M", additions=25, deletions=5),
                    FileChange(path="src/middleware.py", status="A", additions=40, deletions=0),
                ],
            ),
        ],
        diff="@@ -10,3 +10,15 @@\n changes here",
        stats=" 3 files changed, 80 insertions(+), 8 deletions(-)",
        range_description="HEAD~2..HEAD",
        repo_path=Path("/tmp/test-repo"),
    )


@pytest.fixture
def formatter() -> OutputFormatter:
    return OutputFormatter(color=False, pager=False)


class TestMarkdownOutput:
    """Test markdown format output."""

    def test_contains_header(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "Test explanation", "markdown"
        )
        assert "# git-why: HEAD~2..HEAD" in result

    def test_contains_commit_table(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "Test explanation", "markdown"
        )
        assert "| SHA | Author | Message | Files |" in result
        assert "`abc123d`" in result
        assert "`def456a`" in result

    def test_contains_stats(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "Test explanation", "markdown"
        )
        assert "80 insertions" in result

    def test_contains_explanation(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "The auth module was refactored for security.", "markdown"
        )
        assert "The auth module was refactored for security." in result

    def test_save_to_file(
        self, formatter: OutputFormatter, sample_context: AnalysisContext, tmp_path: Path
    ) -> None:
        output_file = str(tmp_path / "output.md")
        formatter.render_analysis(
            sample_context, "Test explanation", "markdown", output_file
        )
        content = Path(output_file).read_text()
        assert "# git-why" in content


class TestJsonOutput:
    """Test JSON format output."""

    def test_valid_json(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "Test explanation", "json"
        )
        data = json.loads(result)
        assert isinstance(data, dict)

    def test_json_structure(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "Test explanation", "json"
        )
        data = json.loads(result)
        assert "range" in data
        assert "commits" in data
        assert "explanation" in data
        assert "stats" in data
        assert "repo" in data

    def test_json_commits(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "Test explanation", "json"
        )
        data = json.loads(result)
        assert len(data["commits"]) == 2
        assert data["commits"][0]["short_sha"] == "abc123d"
        assert len(data["commits"][1]["files"]) == 2

    def test_json_save_to_file(
        self, formatter: OutputFormatter, sample_context: AnalysisContext, tmp_path: Path
    ) -> None:
        output_file = str(tmp_path / "output.json")
        formatter.render_analysis(
            sample_context, "Test explanation", "json", output_file
        )
        content = json.loads(Path(output_file).read_text())
        assert content["explanation"] == "Test explanation"


class TestTerminalOutput:
    """Test terminal format output."""

    def test_returns_explanation(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        result = formatter.render_analysis(
            sample_context, "Test explanation", "terminal"
        )
        assert result == "Test explanation"


class TestHelperMethods:
    """Test formatter helper methods."""

    def test_print_error(self, formatter: OutputFormatter, capsys: pytest.CaptureFixture) -> None:
        formatter.print_error("Something went wrong")
        # Rich outputs to its own console, but we verify no crash

    def test_print_info(self, formatter: OutputFormatter) -> None:
        formatter.print_info("Processing...")
        # Verify no crash

    def test_streaming_start(
        self, formatter: OutputFormatter, sample_context: AnalysisContext
    ) -> None:
        formatter.print_streaming_start(sample_context)
        # Verify no crash
