"""LLM provider integrations — Ollama, OpenAI, Anthropic."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import AsyncIterator, Optional

import httpx

from git_why.analyzer import AnalysisContext
from git_why.config import GitWhyConfig


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def analyze(self, context: AnalysisContext, config: GitWhyConfig) -> str:
        """Send analysis context to the LLM and return the explanation."""

    @abstractmethod
    async def stream(
        self, context: AnalysisContext, config: GitWhyConfig
    ) -> AsyncIterator[str]:
        """Stream the analysis response token by token."""

    def _build_prompt(self, context: AnalysisContext, config: GitWhyConfig) -> str:
        """Build the analysis prompt from context."""
        commit_info_parts = []
        for c in context.commits:
            files_str = ", ".join(f.path for f in c.files) if c.files else "N/A"
            commit_info_parts.append(
                f"- [{c.short_sha}] {c.subject} (by {c.author}, {c.date})\n"
                f"  Files: {files_str}"
            )

        commit_info = "\n".join(commit_info_parts) or "No commit info available"

        return config.analysis_prompt.format(
            commit_info=commit_info,
            diff=context.diff[:8000],  # Hard safety cap for token limits
            stats=context.stats,
        )


class OllamaProvider(LLMProvider):
    """Ollama local LLM provider."""

    async def analyze(self, context: AnalysisContext, config: GitWhyConfig) -> str:
        prompt = self._build_prompt(context, config)
        model = config.get_active_model()

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                response = await client.post(
                    f"{config.ollama_host}/api/generate",
                    json={
                        "model": model,
                        "system": config.system_prompt,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": 0.3,
                            "num_predict": 2048,
                            **config.provider_options,
                        },
                    },
                )
                response.raise_for_status()
                return response.json()["response"]
            except httpx.ConnectError:
                raise LLMError(
                    "Cannot connect to Ollama. Is it running?\n"
                    "  Start it with: ollama serve\n"
                    "  Install from: https://ollama.com"
                )
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    raise LLMError(
                        f"Model '{model}' not found. Pull it with:\n"
                        f"  ollama pull {model}"
                    )
                raise LLMError(f"Ollama API error: {e.response.text}")

    async def stream(
        self, context: AnalysisContext, config: GitWhyConfig
    ) -> AsyncIterator[str]:
        prompt = self._build_prompt(context, config)
        model = config.get_active_model()

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                async with client.stream(
                    "POST",
                    f"{config.ollama_host}/api/generate",
                    json={
                        "model": model,
                        "system": config.system_prompt,
                        "prompt": prompt,
                        "stream": True,
                        "options": {
                            "temperature": 0.3,
                            "num_predict": 2048,
                            **config.provider_options,
                        },
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.strip():
                            data = json.loads(line)
                            if token := data.get("response", ""):
                                yield token
                            if data.get("done", False):
                                break
            except httpx.ConnectError:
                raise LLMError(
                    "Cannot connect to Ollama. Is it running?\n"
                    "  Start it with: ollama serve\n"
                    "  Install from: https://ollama.com"
                )


class OpenAIProvider(LLMProvider):
    """OpenAI API provider."""

    async def analyze(self, context: AnalysisContext, config: GitWhyConfig) -> str:
        prompt = self._build_prompt(context, config)
        model = config.get_active_model()

        try:
            from openai import AsyncOpenAI
        except ImportError:
            raise LLMError(
                "OpenAI package not installed. Install with:\n"
                "  pip install 'git-why[openai]'"
            )

        client = AsyncOpenAI(api_key=config.openai_api_key)
        try:
            response = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": config.system_prompt},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=2048,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            raise LLMError(f"OpenAI API error: {e}")

    async def stream(
        self, context: AnalysisContext, config: GitWhyConfig
    ) -> AsyncIterator[str]:
        prompt = self._build_prompt(context, config)
        model = config.get_active_model()

        try:
            from openai import AsyncOpenAI
        except ImportError:
            raise LLMError("OpenAI package not installed: pip install 'git-why[openai]'")

        client = AsyncOpenAI(api_key=config.openai_api_key)
        try:
            stream = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": config.system_prompt},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=2048,
                stream=True,
            )
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise LLMError(f"OpenAI streaming error: {e}")


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider."""

    async def analyze(self, context: AnalysisContext, config: GitWhyConfig) -> str:
        prompt = self._build_prompt(context, config)
        model = config.get_active_model()

        try:
            from anthropic import AsyncAnthropic
        except ImportError:
            raise LLMError(
                "Anthropic package not installed. Install with:\n"
                "  pip install 'git-why[anthropic]'"
            )

        client = AsyncAnthropic(api_key=config.anthropic_api_key)
        try:
            response = await client.messages.create(
                model=model,
                system=config.system_prompt,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=2048,
            )
            return response.content[0].text
        except Exception as e:
            raise LLMError(f"Anthropic API error: {e}")

    async def stream(
        self, context: AnalysisContext, config: GitWhyConfig
    ) -> AsyncIterator[str]:
        prompt = self._build_prompt(context, config)
        model = config.get_active_model()

        try:
            from anthropic import AsyncAnthropic
        except ImportError:
            raise LLMError(
                "Anthropic package not installed: pip install 'git-why[anthropic]'"
            )

        client = AsyncAnthropic(api_key=config.anthropic_api_key)
        try:
            async with client.messages.stream(
                model=model,
                system=config.system_prompt,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=2048,
            ) as stream:
                async for text in stream.text_stream:
                    yield text
        except Exception as e:
            raise LLMError(f"Anthropic streaming error: {e}")


def get_provider(config: GitWhyConfig) -> LLMProvider:
    """Factory function to get the appropriate LLM provider."""
    providers = {
        "ollama": OllamaProvider,
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
    }

    provider_cls = providers.get(config.provider.lower())
    if not provider_cls:
        raise LLMError(
            f"Unknown provider: '{config.provider}'. "
            f"Supported: {', '.join(providers.keys())}"
        )

    return provider_cls()


class LLMError(Exception):
    """Raised when an LLM operation fails."""
