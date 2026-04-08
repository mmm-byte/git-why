# Contributing to git-why

Thanks for your interest in contributing! Here's how to get started.

## Development Setup

```bash
git clone https://github.com/mmm-byte/git-why.git
cd git-why
pip install -e ".[dev]"
```

## Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=git_why --cov-report=term-missing

# Run specific test file
pytest tests/test_analyzer.py -v
```

## Code Style

We use [Ruff](https://docs.astral.sh/ruff/) for linting and formatting:

```bash
ruff check .
ruff format .
```

## Pull Request Process

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Write tests for your changes
4. Ensure all tests pass (`pytest`)
5. Ensure code passes linting (`ruff check .`)
6. Commit with a clear message
7. Open a Pull Request

## What to Contribute

- **Bug fixes** — Found a bug? Fix it and add a test.
- **New providers** — Add support for more LLM providers (Gemini, Mistral API, etc.)
- **Output formats** — New output formats or improved terminal rendering.
- **Documentation** — Better docs, examples, or tutorials.
- **Performance** — Faster git parsing, smarter diff truncation.

## Architecture

```
git_why/
├── cli.py         # Click CLI entry point and command routing
├── analyzer.py    # Git operations (diff, log, blame, stats)
├── llm.py         # LLM provider integrations (Ollama, OpenAI, Anthropic)
├── formatter.py   # Output formatting (terminal, markdown, JSON)
└── config.py      # Configuration loading (TOML, env vars)
```

Each module has a single responsibility. When adding features, keep this separation clean.

## Code of Conduct

Be respectful, constructive, and inclusive. We follow the [Contributor Covenant](https://www.contributor-covenant.org/).
