"""Tests for configuration management."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from git_why.config import GitWhyConfig


class TestGitWhyConfig:
    """Test configuration loading and overrides."""

    def test_default_values(self) -> None:
        config = GitWhyConfig()
        assert config.provider == "ollama"
        assert config.model == "llama3.2"
        assert config.ollama_host == "http://localhost:11434"
        assert config.output_format == "terminal"
        assert config.max_diff_lines == 500
        assert config.max_commits == 50
        assert config.color is True
        assert config.include_stats is True
        assert config.openai_api_key is None
        assert config.anthropic_api_key is None

    def test_get_active_model_ollama(self) -> None:
        config = GitWhyConfig(provider="ollama", model="mistral")
        assert config.get_active_model() == "mistral"

    def test_get_active_model_ollama_default(self) -> None:
        config = GitWhyConfig(provider="ollama", model="")
        assert config.get_active_model() == "llama3.2"

    def test_get_active_model_openai(self) -> None:
        config = GitWhyConfig(provider="openai", model="")
        assert config.get_active_model() == "gpt-4o-mini"

    def test_get_active_model_anthropic(self) -> None:
        config = GitWhyConfig(provider="anthropic", model="")
        assert config.get_active_model() == "claude-sonnet-4-20250514"

    def test_env_override_provider(self) -> None:
        with patch.dict(os.environ, {"GIT_WHY_PROVIDER": "openai"}):
            config = GitWhyConfig.load()
            assert config.provider == "openai"

    def test_env_override_model(self) -> None:
        with patch.dict(os.environ, {"GIT_WHY_MODEL": "gpt-4o"}):
            config = GitWhyConfig.load()
            assert config.model == "gpt-4o"

    def test_env_override_ollama_host(self) -> None:
        with patch.dict(os.environ, {"GIT_WHY_OLLAMA_HOST": "http://remote:11434"}):
            config = GitWhyConfig.load()
            assert config.ollama_host == "http://remote:11434"

    def test_env_override_openai_key(self) -> None:
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test123"}):
            config = GitWhyConfig.load()
            assert config.openai_api_key == "sk-test123"

    def test_env_override_anthropic_key(self) -> None:
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "ant-test123"}):
            config = GitWhyConfig.load()
            assert config.anthropic_api_key == "ant-test123"

    def test_env_override_output(self) -> None:
        with patch.dict(os.environ, {"GIT_WHY_OUTPUT": "json"}):
            config = GitWhyConfig.load()
            assert config.output_format == "json"

    def test_toml_loading(self, tmp_path: Path) -> None:
        config_file = tmp_path / ".git-why.toml"
        config_file.write_text(
            'provider = "openai"\n'
            'model = "gpt-4o"\n'
            "max_diff_lines = 1000\n"
        )
        config = GitWhyConfig()
        config._apply_toml(config_file)
        assert config.provider == "openai"
        assert config.model == "gpt-4o"
        assert config.max_diff_lines == 1000

    def test_toml_provider_options(self, tmp_path: Path) -> None:
        config_file = tmp_path / ".git-why.toml"
        config_file.write_text(
            "[provider_options]\n"
            "temperature = 0.5\n"
            "num_predict = 4096\n"
        )
        config = GitWhyConfig()
        config._apply_toml(config_file)
        assert config.provider_options["temperature"] == 0.5
        assert config.provider_options["num_predict"] == 4096

    def test_toml_ignores_unknown_keys(self, tmp_path: Path) -> None:
        config_file = tmp_path / ".git-why.toml"
        config_file.write_text('unknown_key = "value"\n')
        config = GitWhyConfig()
        config._apply_toml(config_file)  # Should not raise

    def test_system_prompt_is_set(self) -> None:
        config = GitWhyConfig()
        assert "senior software engineer" in config.system_prompt

    def test_analysis_prompt_has_placeholders(self) -> None:
        config = GitWhyConfig()
        assert "{commit_info}" in config.analysis_prompt
        assert "{diff}" in config.analysis_prompt
        assert "{stats}" in config.analysis_prompt
