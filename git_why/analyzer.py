"""Git repository analysis — extracts diffs, commits, and structural data."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class FileChange:
    """A single file's change in a commit."""

    path: str
    status: str  # A(dded), M(odified), D(eleted), R(enamed)
    additions: int = 0
    deletions: int = 0
    old_path: Optional[str] = None  # For renames


@dataclass
class CommitInfo:
    """Structured information about a git commit."""

    sha: str
    short_sha: str
    author: str
    date: str
    message: str
    files: list[FileChange]

    @property
    def subject(self) -> str:
        """First line of the commit message."""
        return self.message.split("\n")[0]


@dataclass
class AnalysisContext:
    """Complete context for LLM analysis."""

    commits: list[CommitInfo]
    diff: str
    stats: str
    range_description: str
    repo_path: Path


class GitAnalyzer:
    """Extracts and structures git repository data for analysis."""

    def __init__(self, repo_path: Optional[Path] = None) -> None:
        self.repo_path = repo_path or self._find_repo_root()

    def _find_repo_root(self) -> Path:
        """Find the root of the current git repository."""
        try:
            result = self._run_git(["rev-parse", "--show-toplevel"])
            return Path(result.strip())
        except GitError:
            raise GitError(
                "Not a git repository. Run git-why from inside a git repo, "
                "or use --repo to specify a path."
            )

    def _run_git(self, args: list[str], check: bool = True) -> str:
        """Run a git command and return stdout."""
        try:
            result = subprocess.run(
                ["git", "-C", str(self.repo_path), *args],
                capture_output=True,
                text=True,
                check=check,
            )
            return result.stdout
        except subprocess.CalledProcessError as e:
            raise GitError(f"git {' '.join(args)} failed: {e.stderr.strip()}")
        except FileNotFoundError:
            raise GitError("git is not installed or not in PATH.")

    def analyze_range(
        self,
        revision_range: str = "HEAD~1..HEAD",
        max_diff_lines: int = 500,
        file_filter: Optional[str] = None,
    ) -> AnalysisContext:
        """Analyze a range of commits.

        Args:
            revision_range: Git revision range (e.g., "HEAD~3..HEAD", "abc123..def456")
            max_diff_lines: Maximum diff lines to include (prevents token overflow)
            file_filter: Optional glob pattern to filter files (e.g., "*.py")
        """
        commits = self._get_commits(revision_range)
        if not commits:
            raise GitError(f"No commits found in range: {revision_range}")

        diff = self._get_diff(revision_range, max_diff_lines, file_filter)
        stats = self._get_stats(revision_range, file_filter)

        return AnalysisContext(
            commits=commits,
            diff=diff,
            stats=stats,
            range_description=revision_range,
            repo_path=self.repo_path,
        )

    def analyze_file(
        self,
        filepath: str,
        revision_range: str = "HEAD~1..HEAD",
        max_diff_lines: int = 500,
    ) -> AnalysisContext:
        """Analyze changes to a specific file."""
        return self.analyze_range(revision_range, max_diff_lines, file_filter=filepath)

    def analyze_blame(
        self,
        filepath: str,
        line_start: int,
        line_end: Optional[int] = None,
    ) -> AnalysisContext:
        """Analyze why specific lines exist using git blame."""
        if line_end is None:
            line_end = line_start

        blame_output = self._run_git([
            "blame",
            "-L",
            f"{line_start},{line_end}",
            "--porcelain",
            filepath,
        ])

        # Extract unique commit SHAs from blame
        shas = set()
        for line in blame_output.split("\n"):
            parts = line.split()
            if parts and len(parts[0]) == 40:
                shas.add(parts[0])

        # Get full info for each blamed commit
        commits = []
        for sha in sorted(shas):
            commit_info = self._get_commit_detail(sha)
            if commit_info:
                commits.append(commit_info)

        if not commits:
            raise GitError(f"No blame data found for {filepath}:{line_start}-{line_end}")

        # Get the current content of those lines for context
        file_content = self._run_git(["show", f"HEAD:{filepath}"])
        lines = file_content.split("\n")
        relevant_lines = lines[max(0, line_start - 1) : line_end]
        context_snippet = "\n".join(
            f"L{line_start + i}: {line}" for i, line in enumerate(relevant_lines)
        )

        diff_parts = []
        for sha in sorted(shas):
            commit_diff = self._run_git(
                ["show", "--format=", "--patch", sha, "--", filepath],
                check=False,
            )
            if commit_diff.strip():
                diff_parts.append(f"# Commit {sha[:8]}\n{commit_diff}")

        return AnalysisContext(
            commits=commits,
            diff="\n".join(diff_parts) or context_snippet,
            stats=f"Blame for {filepath} lines {line_start}-{line_end}",
            range_description=f"blame:{filepath}:{line_start}-{line_end}",
            repo_path=self.repo_path,
        )

    def _get_commits(self, revision_range: str) -> list[CommitInfo]:
        """Get structured commit data for a range."""
        # Use unique string separators (safe for subprocess args)
        field_sep = "<<GW-F>>"
        record_sep = "<<GW-R>>"
        # Use %s (subject) not %B (body) to avoid trailing-newline duplication
        log_format = f"{record_sep}%H{field_sep}%h{field_sep}%an{field_sep}%ai{field_sep}%s"

        raw = self._run_git([
            "log",
            "--format=" + log_format,
            "--numstat",
            revision_range,
        ])

        commits = []
        # Split by record separator, skip empty first element
        records = raw.split(record_sep)

        for record in records:
            record = record.strip()
            if not record:
                continue

            lines = record.split("\n")
            header = lines[0]

            if field_sep not in header:
                continue

            parts = header.split(field_sep)
            if len(parts) < 5:
                continue

            files: list[FileChange] = []
            for line in lines[1:]:
                line = line.strip()
                if line and "\t" in line:
                    fparts = line.split("\t")
                    if len(fparts) >= 3:
                        adds = int(fparts[0]) if fparts[0] != "-" else 0
                        dels = int(fparts[1]) if fparts[1] != "-" else 0
                        files.append(
                            FileChange(
                                path=fparts[2],
                                status="M",
                                additions=adds,
                                deletions=dels,
                            )
                        )

            commits.append(
                CommitInfo(
                    sha=parts[0],
                    short_sha=parts[1],
                    author=parts[2],
                    date=parts[3],
                    message=parts[4].strip(),
                    files=files,
                )
            )

        return commits

    def _get_commit_detail(self, sha: str) -> Optional[CommitInfo]:
        """Get details for a single commit by SHA."""
        sep = "---GIT-WHY-SEP---"
        raw = self._run_git(
            ["show", "--format=" + f"%H{sep}%h{sep}%an{sep}%ai{sep}%B", "--stat", sha],
            check=False,
        )
        if not raw.strip():
            return None

        first_line = raw.split("\n")[0]
        parts = first_line.split(sep)
        if len(parts) < 5:
            return None

        return CommitInfo(
            sha=parts[0],
            short_sha=parts[1],
            author=parts[2],
            date=parts[3],
            message=parts[4].strip(),
            files=[],
        )

    def _get_diff(
        self,
        revision_range: str,
        max_lines: int,
        file_filter: Optional[str] = None,
    ) -> str:
        """Get the unified diff for a range, truncated if needed."""
        args = ["diff", revision_range, "--unified=3"]
        if file_filter:
            args.extend(["--", file_filter])

        raw_diff = self._run_git(args)
        lines = raw_diff.split("\n")

        if len(lines) > max_lines:
            truncated = lines[:max_lines]
            truncated.append(
                f"\n... truncated ({len(lines) - max_lines} lines omitted, "
                f"use --max-diff to increase) ..."
            )
            return "\n".join(truncated)

        return raw_diff

    def _get_stats(
        self, revision_range: str, file_filter: Optional[str] = None
    ) -> str:
        """Get diffstat summary for a range."""
        args = ["diff", "--stat", revision_range]
        if file_filter:
            args.extend(["--", file_filter])
        return self._run_git(args).strip()

    def get_current_branch(self) -> str:
        """Return the current branch name."""
        return self._run_git(["rev-parse", "--abbrev-ref", "HEAD"]).strip()

    def get_remote_url(self) -> Optional[str]:
        """Return the origin remote URL, or None."""
        try:
            return self._run_git(["remote", "get-url", "origin"]).strip()
        except GitError:
            return None


class GitError(Exception):
    """Raised when a git operation fails."""
