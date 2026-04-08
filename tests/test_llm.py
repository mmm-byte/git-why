"""Tests for LLM provider integrations."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from git_why.analyzer import AnalysisContext, CommitInfo, FileChange
from git_why.config import GitWhyConfig
from git_why.llm import (
    AnthropicProvider,
    LLMError,
    OllamaProvider,
    OpenAIProvider,
    get_provider,
)


@pytest.fixture
def sample_context() -> AnalysisContext:
    """Create a sample analysis context for testing."""
    return AnalysisContext(
        commits=[
            CommitInfo(
                sha="abc123def456789",
                short_sha="abc123d",
                author="Test Author",
                date="2026-04-08",
                message="Fix authentication bypass in login handler",
                files=[
                    FileChange(path="src/auth.py", status="M", additions=15, deletions=3),
                    FileChange(path="tests/test_auth.py", status="M", additions=30, deletions=0),
                ],
            )
        ],
        diff="@@ -10,3 +10,15 @@\n-    return True\n+    if not validate_token(token):\n+        raise AuthError('Invalid token')",
        stats=" src/auth.py       | 18 ++++++++++++---\n tests/test_auth.py | 30 +++++++++++++++++++++\n 2 files changed, 45 insertions(+), 3 deletions(-)",
        range_description="HEAD~1..HEAD",
        repo_path=Path("/tmp/test-repo"),
    )


@pytest.fixture
def default_config() -> GitWhyConfig:
    """Create a default configuration."""
    return GitWhyConfig()


class TestGetProvider:
    """Test the provider factory function."""

    def test_ollama_provider(self) -> None:
        config = GitWhyConfig(provider="ollama")
        provider = get_provider(config)
        assert isinstance(provider, OllamaProvider)

    def test_openai_provider(self) -> None:
        config = GitWhyConfig(provider="openai")
        provider = get_provider(config)
        assert isinstance(provider, OpenAIProvider)

    def test_anthropic_provider(self) -> None:
        config = GitWhyConfig(provider="anthropic")
        provider = get_provider(config)
        assert isinstance(provider, AnthropicProvider)

    def test_case_insensitive(self) -> None:
        config = GitWhyConfig(provider="Ollama")
        provider = get_provider(config)
        assert isinstance(provider, OllamaProvider)

    def test_unknown_provider_raises(self) -> None:
        config = GitWhyConfig(provider="unknown")
        with pytest.raises(LLMError, match="Unknown provider"):
            get_provider(config)


class TestOllamaProvider:
    """Test Ollama provider."""

    def test_build_prompt(
        self, sample_context: AnalysisContext, default_config: GitWhyConfig
    ) -> None:
        provider = OllamaProvider()
        prompt = provider._build_prompt(sample_context, default_config)
        assert "abc123d" in prompt
        assert "Fix authentication bypass" in prompt
        assert "src/auth.py" in prompt

    @pytest.mark.asyncio
    async def test_connection_error(
        self, sample_context: AnalysisContext
    ) -> None:
        config = GitWhyConfig(ollama_host="http://127.0.0.1:19")
        provider = OllamaProvider()
        with pytest.raises(LLMError, match="Cannot connect to Ollama"):
            await provider.analyze(sample_context, config)


class TestPromptBuilding:
    """Test prompt construction across providers."""

    def test_prompt_includes_commit_info(
        self, sample_context: AnalysisContext, default_config: GitWhyConfig
    ) -> None:
        provider = OllamaProvider()
        prompt = provider._build_prompt(sample_context, default_config)
        assert "abc123d" in prompt
        assert "Test Author" in prompt
        assert "2026-04-08" in prompt

    def test_prompt_includes_diff(
        self, sample_context: AnalysisContext, default_config: GitWhyConfig
    ) -> None:
        provider = OllamaProvider()
        prompt = provider._build_prompt(sample_context, default_config)
        assert "validate_token" in prompt

    def test_prompt_includes_stats(
        self, sample_context: AnalysisContext, default_config: GitWhyConfig
    ) -> None:
        provider = OllamaProvider()
        prompt = provider._build_prompt(sample_context, default_config)
        assert "45 insertions" in prompt

    def test_prompt_includes_file_paths(
        self, sample_context: AnalysisContext, default_config: GitWhyConfig
    ) -> None:
        provider = OllamaProvider()
        prompt = provider._build_prompt(sample_context, default_config)
        assert "src/auth.py" in prompt
        assert "tests/test_auth.py" in prompt

    def test_prompt_with_empty_commits(self, default_config: GitWhyConfig) -> None:
        context = AnalysisContext(
            commits=[],
            diff="some diff",
            stats="some stats",
            range_description="HEAD~1..HEAD",
            repo_path=Path("/tmp"),
        )
        provider = OllamaProvider()
        prompt = provider._build_prompt(context, default_config)
        assert "No commit info available" in prompt

    def test_diff_safety_cap(self, default_config: GitWhyConfig) -> None:
        """Verify that extremely long diffs are capped in the prompt."""
        long_diff = "x" * 20000
        context = AnalysisContext(
            commits=[],
            diff=long_diff,
            stats="",
            range_description="HEAD~1..HEAD",
            repo_path=Path("/tmp"),
        )
        provider = OllamaProvider()
        prompt = provider._build_prompt(context, default_config)
        # The diff in the prompt should be capped at 8000 chars
        assert len(prompt) < len(long_diff)
