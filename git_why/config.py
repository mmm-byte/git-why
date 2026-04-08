"""Configuration management for git-why."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

if sys.version_info >= (3, 11):
    import tomllib
else:
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib  # type: ignore[no-redef]


_DEFAULT_SYSTEM_PROMPT = (
    "You are a senior software engineer explaining code changes to a teammate. "
    "Focus on the INTENT and REASONING behind the changes — not just what changed, "
    "but WHY it changed. Identify architectural decisions, bug fixes, refactoring "
    "patterns, and potential downstream impacts. Be concise and technical."
)

_DEFAULT_ANALYSIS_PROMPT = """\
Analyze the following git changes and explain the reasoning behind them.

## Commit Information
{commit_info}

## Diff
```
{diff}
```

## File Statistics
{stats}

Respond with the following sections:

### Summary
A 1-2 sentence summary of the overall change intent.

### Why These Changes Were Made
Explain the reasoning, motivation, and context behind each logical group of changes.

### Architectural Impact
Describe any structural or design implications.

### Potential Risks
Note any risks, edge cases, or things a reviewer should watch for.
"""


@dataclass
class GitWhyConfig:
    """Configuration for git-why."""

    # LLM provider settings
    provider: str = "ollama"
    model: str = "llama3.2"
    ollama_host: str = "http://localhost:11434"
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None

    # Analysis settings
    max_diff_lines: int = 500
    max_commits: int = 50
    include_stats: bool = True
    include_file_contents: bool = False

    # Output settings
    output_format: str = "terminal"  # terminal, markdown, json
    color: bool = True
    pager: bool = True

    # Prompts
    system_prompt: str = _DEFAULT_SYSTEM_PROMPT
    analysis_prompt: str = _DEFAULT_ANALYSIS_PROMPT

    # Extra provider-specific options
    provider_options: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, repo_path: Optional[Path] = None) -> "GitWhyConfig":
        """Load configuration from files and environment variables.

        Priority (highest to lowest):
        1. Environment variables (GIT_WHY_*)
        2. Repository-level .git-why.toml
        3. User-level ~/.config/git-why/config.toml
        4. Defaults
        """
        config = cls()

        # Load user-level config
        user_config_path = Path.home() / ".config" / "git-why" / "config.toml"
        if user_config_path.exists():
            config._apply_toml(user_config_path)

        # Load repo-level config
        if repo_path:
            repo_config_path = repo_path / ".git-why.toml"
            if repo_config_path.exists():
                config._apply_toml(repo_config_path)

        # Apply environment variables
        config._apply_env()

        return config

    def _apply_toml(self, path: Path) -> None:
        """Apply settings from a TOML file."""
        with open(path, "rb") as f:
            data = tomllib.load(f)

        for key, value in data.items():
            if key == "provider_options":
                self.provider_options.update(value)
            elif hasattr(self, key):
                setattr(self, key, value)

    def _apply_env(self) -> None:
        """Apply settings from environment variables."""
        env_map = {
            "GIT_WHY_PROVIDER": "provider",
            "GIT_WHY_MODEL": "model",
            "GIT_WHY_OLLAMA_HOST": "ollama_host",
            "GIT_WHY_OUTPUT": "output_format",
            "OPENAI_API_KEY": "openai_api_key",
            "ANTHROPIC_API_KEY": "anthropic_api_key",
        }
        for env_var, attr in env_map.items():
            value = os.environ.get(env_var)
            if value is not None:
                setattr(self, attr, value)

    def get_active_model(self) -> str:
        """Return the model identifier for the active provider."""
        if self.provider == "ollama":
            return self.model or "llama3.2"
        elif self.provider == "openai":
            return self.model or "gpt-4o-mini"
        elif self.provider == "anthropic":
            return self.model or "claude-sonnet-4-20250514"
        return self.model
