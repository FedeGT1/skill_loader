# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Setup

```bash
uv sync
cp .env.example .env   # then fill in real Azure OpenAI credentials
```

Required env vars (in `.env`):
- `AZURE_OPENAI_ENDPOINT` — e.g. `https://my-hub.openai.azure.com/`
- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_DEPLOYMENT` — deployment name, e.g. `gpt-4o`
- `AZURE_OPENAI_API_VERSION` — defaults to `2024-02-01`

## Running

```bash
# Single skill
uv run skill_loader.py --skill ./skills/traduttore --user "your message here"

# Auto-select from a folder of skills (two-step: routing call + execution call)
uv run skill_loader.py --skills-dir ./skills --user "your message here"

# Dry-run: print the system prompt without calling the API
uv run skill_loader.py --skills-dir ./skills --user "your message here" --dry-run
```

## Skill folder format

```
my-skill/
  SKILL.md          ← required; YAML frontmatter (name, description) + markdown body
  references/       ← optional files loaded on-demand
    extra.md
    rules.md
```

`SKILL.md` frontmatter:
```yaml
---
name: My Skill
description: One-line description used as level-1 context
---
Markdown body with full instructions...
```

## Architecture

The single entry point is `skill_loader.py`. The key design is **progressive disclosure** — context is injected into the system prompt in three tiers:

1. **Level 1 — always loaded**: `name` + `description` from SKILL.md frontmatter.
2. **Level 2 — body**: full markdown body of SKILL.md.
3. **Level 3 — references**: files under `references/` are loaded only when a keyword from the filename appears in the user message (simple substring heuristic in `build_system_prompt`). Links in the body must use the format `[text](references/filename.md)` for `extract_references_from_body` to detect them.

When `--skills-dir` is used, there is a preliminary **routing call** (`select_skill`): the model receives only the list of `name: description` pairs and returns the name of the best-fit skill (`temperature=0`, `max_tokens=32`). The chosen skill is then loaded fully for the main call. The `--skill` mode skips routing entirely.

The main `call_azure_openai` uses `temperature=0.2` and a single-turn `[system, user]` message structure.
