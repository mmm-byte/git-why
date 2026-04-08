"""Tests for git repository analysis."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from git_why.analyzer import (
    AnalysisContext,
    CommitInfo,
    FileChange,
    GitAnalyzer,
    GitError,
)


class TestFileChange:
    """Test FileChange dataclass."""

    def test_basic_change(self) -> None:
        fc = FileChange(path="src/main.py", status="M", additions=10, deletions=3)
        assert fc.path == "src/main.py"
        assert fc.status == "M"
        assert fc.additions == 10
        assert fc.deletions == 3

    def test_rename(self) -> None:
        fc = FileChange(path="new.py", status="R", old_path="old.py")
        assert fc.old_path == "old.py"

    def test_default_counts(self) -> None:
        fc = FileChange(path="test.py", status="A")
        assert fc.additions == 0
        assert fc.deletions == 0


class TestCommitInfo:
    """Test CommitInfo dataclass."""

    def test_subject_single_line(self) -> None:
        ci = CommitInfo(
            sha="abc123def456",
            short_sha="abc123d",
            author="Test Author",
            date="2026-04-08",
            message="Fix login bug",
            files=[],
        )
        assert ci.subject == "Fix login bug"

    def test_subject_multiline(self) -> None:
        ci = CommitInfo(
            sha="abc123def456",
            short_sha="abc123d",
            author="Test Author",
            date="2026-04-08",
            message="Fix login bug\n\nDetailed description here.",
            files=[],
        )
        assert ci.subject == "Fix login bug"


class TestGitAnalyzer:
    """Test GitAnalyzer with a real temporary git repo."""

    @pytest.fixture
    def git_repo(self, tmp_path: Path) -> Path:
        """Create a temporary git repository with some commits."""
        repo = tmp_path / "test-repo"
        repo.mkdir()

        # Init repo
        subprocess.run(["git", "init"], cwd=repo, capture_output=True, check=True)
        subprocess.run(
            ["git", "config", "user.email", "test@test.com"],
            cwd=repo, capture_output=True, check=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test User"],
            cwd=repo, capture_output=True, check=True,
        )

        # First commit
        (repo / "main.py").write_text("print('hello')\n")
        subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
        subprocess.run(
            ["git", "commit", "-m", "Initial commit"],
            cwd=repo, capture_output=True, check=True,
        )

        # Second commit
        (repo / "main.py").write_text("print('hello world')\n")
        (repo / "utils.py").write_text("def helper():\n    pass\n")
        subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
        subprocess.run(
            ["git", "commit", "-m", "Add utils and update greeting"],
            cwd=repo, capture_output=True, check=True,
        )

        # Third commit
        (repo / "config.py").write_text("DEBUG = True\n")
        subprocess.run(["git", "add", "."], cwd=repo, capture_output=True, check=True)
        subprocess.run(
            ["git", "commit", "-m", "Add configuration file"],
            cwd=repo, capture_output=True, check=True,
        )

        return repo

    def test_find_repo_root(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        assert analyzer.repo_path == git_repo

    def test_not_a_repo(self) -> None:
        # Use a path that definitely has no parent .git either
        with pytest.raises((GitError, Exception)):
            analyzer = GitAnalyzer(Path("/tmp/definitely-not-a-git-repo-xyz"))
            # If the constructor didn't raise, analyze_range should
            analyzer.analyze_range("HEAD~1..HEAD")

    def test_analyze_last_commit(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        ctx = analyzer.analyze_range("HEAD~1..HEAD")
        assert isinstance(ctx, AnalysisContext)
        assert len(ctx.commits) == 1
        assert "config.py" in ctx.diff
        assert ctx.range_description == "HEAD~1..HEAD"

    def test_analyze_multiple_commits(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        ctx = analyzer.analyze_range("HEAD~2..HEAD")
        assert len(ctx.commits) == 2

    def test_analyze_file_filter(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        ctx = analyzer.analyze_file("main.py", "HEAD~2..HEAD")
        assert "main.py" in ctx.diff
        # config.py changes should not be in a main.py-filtered diff
        assert "DEBUG" not in ctx.diff

    def test_diff_truncation(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        ctx = analyzer.analyze_range("HEAD~2..HEAD", max_diff_lines=2)
        assert "truncated" in ctx.diff

    def test_empty_range_raises(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        with pytest.raises(GitError, match="No commits found"):
            analyzer.analyze_range("HEAD..HEAD")

    def test_get_current_branch(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        branch = analyzer.get_current_branch()
        assert branch in ("main", "master")

    def test_get_remote_url_none(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        assert analyzer.get_remote_url() is None

    def test_stats_output(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        ctx = analyzer.analyze_range("HEAD~1..HEAD")
        assert "config.py" in ctx.stats

    def test_commit_has_files(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        ctx = analyzer.analyze_range("HEAD~2..HEAD")
        total_files = sum(len(c.files) for c in ctx.commits)
        assert total_files >= 2

    def test_blame_analysis(self, git_repo: Path) -> None:
        analyzer = GitAnalyzer(git_repo)
        ctx = analyzer.analyze_blame("main.py", 1, 1)
        assert len(ctx.commits) >= 1
        assert "blame" in ctx.range_description
