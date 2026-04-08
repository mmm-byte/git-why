<p align="center">
  <img src="https://raw.githubusercontent.com/mmm-byte/git-why/main/docs/assets/logo.svg" alt="git-why" width="120">
</p>

<h1 align="center">git-why</h1>

<p align="center">
  <strong>Understand the reasoning behind code changes — not just the diff, but the <em>why</em>.</strong>
</p>

<p align="center">
  <a href="https://pypi.org/project/git-why/"><img src="https://img.shields.io/pypi/v/git-why?color=blue&label=PyPI" alt="PyPI"></a>
  <a href="https://github.com/mmm-byte/git-why/actions"><img src="https://img.shields.io/github/actions/workflow/status/mmm-byte/git-why/ci.yml?label=CI" alt="CI"></a>
  <a href="https://github.com/mmm-byte/git-why/blob/main/LICENSE"><img src="https://img.shields.io/github/license/mmm-byte/git-why?color=green" alt="License"></a>
  <a href="https://github.com/mmm-byte/git-why"><img src="https://img.shields.io/github/stars/mmm-byte/git-why?style=social" alt="Stars"></a>
</p>

<p align="center">
  AI-powered git analysis that explains <em>intent</em>, <em>architectural decisions</em>, and <em>downstream impact</em> — all running locally with Ollama. No API keys required.
</p>

---

## The Problem

```bash
git log --oneline
# a1b2c3d Refactor auth module
# d4e5f6g Update middleware
# g7h8i9j Fix edge case
```

You see **what** changed, but not **why**. Who has time to read 500 lines of diff?

## The Solution

```bash
git-why HEAD~3..HEAD
```

```
╭─────────────────── Analysis ───────────────────╮
│ git-why HEAD~3..HEAD                            │
╰─────────────────────────────────────────────────╯
┏━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━┓
┃ SHA     ┃ Author     ┃ Message                 ┃ Files ┃
┡━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━┩
│ a1b2c3d │ Alice      │ Refactor auth module    │     3 │
│ d4e5f6g │ Bob        │ Update middleware        │     2 │
│ g7h8i9j │ Alice      │ Fix edge case           │     1 │
└─────────┴────────────┴─────────────────────────┴───────┘

╭────────────── Why These Changes? ──────────────╮
│                                                 │
│ ### Summary                                     │
│ Authentication was refactored from session-based│
│ to JWT tokens to support the new mobile API.    │
│                                                 │
│ ### Why These Changes Were Made                 │
│ The session-based auth couldn't scale across    │
│ multiple server instances. JWT tokens are       │
│ stateless and eliminate the shared session       │
│ store bottleneck.                               │
│                                                 │
│ ### Architectural Impact                        │
│ - Auth is now stateless (no Redis dependency)   │
│ - Middleware validates tokens on every request   │
│ - Token refresh logic added to prevent expiry   │
│                                                 │
│ ### Potential Risks                             │
│ - Token revocation requires a blocklist         │
│ - Existing sessions will be invalidated         │
╰─────────────────────────────────────────────────╯
```

## Install

```bash
pip install git-why
```

That's it. No config files, no accounts, no setup.

## Quick Start

```bash
# Make sure Ollama is running (https://ollama.com)
ollama pull llama3.2

# Explain the last commit
git-why

# Explain the last 5 commits
git-why HEAD~5..HEAD

# Explain changes between branches
git-why main..feature/auth

# Explain changes to a specific file
git-why file src/auth.py

# Explain why a specific line exists
git-why blame src/auth.py:42

# Explain a line range
git-why blame src/auth.py:10-25
```

## Features

- **Local-first** — Runs entirely on your machine via [Ollama](https://ollama.com). Your code never leaves your computer.
- **Zero config** — Works out of the box. `pip install` and go.
- **Smart analysis** — Explains intent, architectural decisions, and risks — not just a diff summary.
- **Multiple providers** — Ollama (default), OpenAI, or Anthropic. Use whatever you have.
- **Flexible output** — Rich terminal (default), Markdown, or JSON. Pipe it anywhere.
- **Streaming** — See the analysis as it's generated, token by token.
- **File targeting** — Zoom in on specific files or even specific lines.
- **Blame integration** — `git-why blame` traces the reasoning behind any line of code.

## Output Formats

```bash
# Beautiful terminal output (default)
git-why HEAD~3..HEAD

# Markdown — great for PRs and docs
git-why HEAD~3..HEAD --format markdown

# JSON — for scripts and pipelines
git-why HEAD~3..HEAD --format json

# Save to file
git-why HEAD~3..HEAD --format markdown -o analysis.md
```

## Configuration

git-why works without any configuration. To customize, create a config file:

**Per-repository** — `.git-why.toml` in your repo root:
```toml
provider = "ollama"
model = "llama3.2"
max_diff_lines = 1000

[provider_options]
temperature = 0.3
```

**Global** — `~/.config/git-why/config.toml`

**Environment variables** override everything:
```bash
export GIT_WHY_PROVIDER=openai
export GIT_WHY_MODEL=gpt-4o-mini
export OPENAI_API_KEY=sk-...
```

## Providers

| Provider | Setup | Best For |
|----------|-------|----------|
| **Ollama** (default) | `ollama pull llama3.2` | Privacy, offline use, no cost |
| **OpenAI** | `pip install 'git-why[openai]'` | Highest quality analysis |
| **Anthropic** | `pip install 'git-why[anthropic]'` | Detailed reasoning |

```bash
# Use OpenAI
git-why --provider openai --model gpt-4o HEAD~3..HEAD

# Use Anthropic
git-why --provider anthropic HEAD~3..HEAD
```

## Use Cases

**Code Review Prep**
```bash
# Understand a PR before reviewing it
git-why main..feature/payments
```

**Onboarding**
```bash
# Understand why code is written this way
git-why blame src/core/engine.py:150-200
```

**Incident Response**
```bash
# What changed recently that could have caused the bug?
git-why HEAD~10..HEAD --format markdown -o recent-changes.md
```

**Documentation**
```bash
# Generate change documentation
git-why v1.0..v2.0 --format markdown -o CHANGELOG-analysis.md
```

## Development

```bash
git clone https://github.com/mmm-byte/git-why.git
cd git-why
pip install -e ".[dev]"
pytest
```

Run the linter:
```bash
ruff check .
ruff format .
```

## How It Works

1. **Extract** — Parses git log, diffs, and file stats for the specified range
2. **Structure** — Organizes commits, file changes, and statistics into a structured context
3. **Analyze** — Sends the structured context to an LLM with a carefully crafted prompt
4. **Format** — Renders the analysis as rich terminal output, Markdown, or JSON

The prompt engineering focuses on extracting **intent** and **reasoning**, not summarization. The LLM is instructed to act as a senior engineer explaining changes to a teammate.

## Comparison

| Feature | git-why | git log | GitHub Copilot | AI Commit Tools |
|---------|---------|---------|----------------|-----------------|
| Explains reasoning | ✅ | ❌ | Partial | ❌ |
| Runs locally | ✅ | ✅ | ❌ | ❌ |
| No API key needed | ✅ | ✅ | ❌ | ❌ |
| Blame integration | ✅ | ❌ | ❌ | ❌ |
| Multiple output formats | ✅ | ❌ | ❌ | ❌ |
| Free | ✅ | ✅ | ❌ | Varies |

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

[MIT](LICENSE) — use it however you want.
