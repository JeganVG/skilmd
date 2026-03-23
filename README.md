# skilmd

**Living SKILL.md generator for AI coding agents.**

Every time you start a new AI coding session, the agent wastes tokens re-exploring your codebase from scratch. `skilmd` solves this by generating and maintaining a `SKILL.md` — a structured guide that tells your agent everything it needs to know before writing a single line of code.

---

## The Problem

```
New session → agent explores 50,000 lines of code → burns 10k tokens → still hallucinates class names
```

## The Solution

```
skilmd synthesis → SKILL.md generated once
Every commit    → skilmd inc --diff patch.diff → SKILL.md auto-updated
New session     → agent reads SKILL.md → starts informed, zero exploration
```

---

## Install

```bash
pip install skilmd
```

Or from source:
```bash
git clone https://github.com/yourusername/skilmd
cd skilmd
pip install -e .
```

**Requirements:** Python 3.11+

---

## Quick Start

```bash
# 1. Initialize config in your project
cd your-project
skilmd init

# 2. Edit skilmd.yml — set your model provider and API key env var

# 3. Generate SKILL.md from your full codebase
skilmd synthesis

# 4. On every patch, update incrementally
git diff HEAD~1 HEAD > patch.diff
skilmd inc --diff patch.diff

# 5. Verify SKILL.md is still accurate
skilmd verify
```

---

## Commands

### `skilmd init`
Creates `skilmd.yml` in the project root with default configuration.

```bash
skilmd init --project-root .
skilmd init --git-hook   # also installs post-commit git hook
```

### `skilmd synthesis`
Full codebase scan — generates `SKILL.md` from scratch. Run this once.

```bash
skilmd synthesis
skilmd synthesis --project-root /path/to/project
skilmd synthesis --output docs/SKILL.md
```

### `skilmd inc --diff <patch>`
Incremental update — reads a diff file and updates only affected sections of `SKILL.md`.
Much cheaper in tokens than a full synthesis.

```bash
# From a saved diff file
skilmd inc --diff patch.diff

# Directly from git
git diff HEAD~1 HEAD > /tmp/last.diff && skilmd inc --diff /tmp/last.diff
```

### `skilmd verify`
Cross-checks every claim in `SKILL.md` against the actual codebase.
Reports valid, stale, and hallucinated claims.

```bash
skilmd verify
```

---

## Configuration (`skilmd.yml`)

```yaml
project_name: "MyProject"
language: auto          # auto | cpp | python | go | rust | typescript

include_paths:
  - .

exclude_paths:
  - .git
  - thirdparty
  - build
  - node_modules

output_file: SKILL.md

# Synthesis uses a powerful model (run once)
synthesis_provider: openai       # openai | anthropic | gemini
synthesis_model: gpt-4o-mini
synthesis_api_key_env: OPENAI_API_KEY

# Incremental uses a cheaper/faster model (runs on every commit)
inc_provider: openai
inc_model: gpt-4o-mini
inc_api_key_env: OPENAI_API_KEY

max_file_size_kb: 100
skill_depth: 2
git_hook: false
```

### Supported Providers

| Provider | synthesis_provider value | Example model |
|---|---|---|
| OpenAI | `openai` | `gpt-4o-mini`, `gpt-4o` |
| Anthropic | `anthropic` | `claude-haiku-4-5-20251001`, `claude-sonnet-4-6` |
| Google Gemini | `gemini` | `gemini-2.5-flash`, `gemini-2.5-pro` |

---

## Git Hook (Auto-update on Commit)

```bash
skilmd init --git-hook
```

Or set `git_hook: true` in `skilmd.yml` and re-run `skilmd init`.

After installation, every `git commit` automatically runs `skilmd inc` on the diff — keeping `SKILL.md` always current with zero manual effort.

---

## What SKILL.md Looks Like

```markdown
# TaskManager — Agent Skill Guide

## What This Project Is
A C++17 CLI task manager with in-memory storage and file persistence.
This is NOT a web backend — no HTTP, no database, no frontend.

## Core Domain Concepts

### Task (src/task.hpp)
struct Task {
    int id;
    std::string title;
    Priority priority;   // enum class: LOW, MEDIUM, HIGH
    Status status;       // enum class: PENDING, IN_PROGRESS, DONE
};

## Patterns to Follow
### Adding a filter method
Always add to BOTH task_manager.hpp and task_manager.cpp...

## What NOT to Do
- Do NOT create raw pointers — use std::optional, std::vector
- Do NOT skip storage.save(manager) after mutations
```

---

## Why Not Just Use Skilgen?

| Feature | Skilgen | skilmd |
|---|---|---|
| Full synthesis | ✓ | ✓ |
| Incremental patch updates | ✗ | ✓ |
| Git hook auto-update | ✗ | ✓ |
| Verify / hallucination check | ✗ | ✓ |
| C++ / systems codebase focus | ✗ | ✓ |
| Works without OpenAI | Partial | ✓ |
| Single output file | ✗ | ✓ |

---

## License

MIT
