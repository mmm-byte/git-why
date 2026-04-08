"""Tests for CLI interface."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from git_why.cli import main, _parse_blame_target, _parse_line_range


class TestParseBlameTarget:
    """Test blame target parsing."""

    def test_simple_line(self) -> None:
        filepath, line_spec = _parse_blame_target("src/main.py:42")
        assert filepath == "src/main.py"
        assert line_spec == "42"

    def test_line_range(self) -> None:
        filepath, line_spec = _parse_blame_target("src/main.py:10-25")
        assert filepath == "src/main.py"
        assert line_spec == "10-25"

    def test_nested_path(self) -> None:
        filepath, line_spec = _parse_blame_target("src/auth/handlers.py:5")
        assert filepath == "src/auth/handlers.py"
        assert line_spec == "5"

    def test_no_colon_raises(self) -> None:
        with pytest.raises(ValueError, match="Invalid blame target"):
            _parse_blame_target("src/main.py")


class TestParseLineRange:
    """Test line range parsing."""

    def test_single_line(self) -> None:
        start, end = _parse_line_range("42")
        assert start == 42
        assert end == 42

    def test_range(self) -> None:
        start, end = _parse_line_range("10-25")
        assert start == 10
        assert end == 25

    def test_same_line_range(self) -> None:
        start, end = _parse_line_range("5-5")
        assert start == 5
        assert end == 5


class TestCLI:
    """Test CLI commands."""

    def test_version_flag(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "git-why" in result.output

    def test_version_command(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["version"])
        assert result.exit_code == 0
        assert "git-why" in result.output

    def test_config_command(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["config"])
        assert result.exit_code == 0

    def test_no_repo_error(self, tmp_path: Path) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["--repo", str(tmp_path / "nonexistent")])
        # Should fail because path doesn't exist
        assert result.exit_code != 0

    def test_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "Understand the reasoning" in result.output

    def test_file_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["file", "--help"])
        assert result.exit_code == 0
        assert "Explain changes to a specific file" in result.output

    def test_blame_help(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["blame", "--help"])
        assert result.exit_code == 0
        assert "Explain why specific lines exist" in result.output
