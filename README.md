# CrowdWisdomTrading Hermes Marketing Agent

Production-oriented Python tooling for a native Hermes multi-agent marketing team with an Obsidian
knowledge base. It covers strategy and competitor research, recent-ad intelligence, pain and concept
analysis, data-grounded ad scripts, multi-platform influencer discovery, draft-only outreach, native
Kanban, reusable Hermes skills, Telegram chat, and a growth-learning loop.

## Architecture

```text
Telegram
  -> Hermes orchestrator profile
    -> native Hermes Kanban and specialist profiles
      -> Python CLI
        -> Apify + configured OpenAI-compatible LLM
          -> JSON artifacts + Obsidian Markdown reports
```

Hermes is the agent runtime and Kanban owner. The Python package is the deterministic integration,
normalization, validation, scoring, and persistence layer. Obsidian is the reviewable reporting and
learning surface.

All non-secret runtime values live in [`config/project.json`](config/project.json). Kanban cards and
dependencies live in [`config/kanban.json`](config/kanban.json). LLM prompt templates live under
[`config/prompts/`](config/prompts/). Skills read configuration instead of duplicating actor IDs,
thresholds, model names, queries, paths, or brand facts.

## Prerequisites

- Python 3.11 or newer
- Official Nous Research Hermes Agent
- An OpenAI-compatible API key
- An Apify API token
- A Telegram BotFather token for the required chat integration

The original brief names OpenRouter or NVIDIA as the LLM provider. The checked-in configuration
currently targets OpenAI because that was the project-owner direction. The integration is
OpenAI-compatible: for strict assignment-provider compliance, change only `llm.base_url`,
`llm.model`, and `llm.provider` in `config/project.json`, then supply the matching key through
`OPENAI_API_KEY`.

## Clean setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Fill the secret values in `.env`. Never commit that file. `TELEGRAM_ALLOWED_USERS` should contain
comma-separated numeric Telegram user IDs in production. If it is initially empty, Hermes pairing
can populate the allowlist after the first private message to the bot.

Validate the deterministic layer:

```powershell
cwt-marketing doctor
cwt-marketing telegram-check
pytest --cov=cwt_marketing
ruff check .
python -m pip check
```

Configure Hermes, install its messaging dependency when needed, migrate profile configuration, and
create the native Kanban graph:

```powershell
.\scripts\setup_hermes.ps1
.\scripts\bootstrap_kanban.ps1
hermes -p cwt-orchestrator doctor
hermes -p cwt-orchestrator gateway run
```

The Telegram token is copied only to the messaging-enabled orchestrator profile. Specialist profiles
receive only the credentials required for their work.

For the first private chat, send any message to the bot, then approve the displayed pairing code:

```powershell
hermes -p cwt-orchestrator pairing list
hermes -p cwt-orchestrator pairing approve telegram <code>
```

After approval, keep the gateway running with `hermes -p cwt-orchestrator gateway run`. Ready Kanban
cards can be dispatched as soon as the gateway starts, so use the production project configuration
before launching it.

## Commands

```powershell
cwt-marketing strategy
cwt-marketing scrape-ads
cwt-marketing analyze-ads <selected-ads.json>
cwt-marketing create-ad --analysis-file <ad-analysis.json>
cwt-marketing find-influencers
cwt-marketing draft-outreach <influencers.json>
cwt-marketing growth-loop --strategy-file <strategy.json> --ad-script-file <script.json>
cwt-marketing run-all
```

`run-all` writes a manifest with status, outputs, and errors. Product JSON inputs are discovered from
the configured glob patterns; the two supplied root-level JSON files are used without embedding their
names in Python.

## Ad-selection semantics

Meta's public library does not provide conversion rate or ROAS for ordinary commercial ads. This
project therefore uses an auditable proxy score configured in `config/project.json`. Every selected
record includes its score and evidence. The output explicitly states that prioritization is not proof
of conversion performance.

## Outputs

- Canonical generated JSON: `artifacts/runs/<run-id>/`
- Raw research inputs: `artifacts/raw/`
- Human-reviewable reports: `obsidian-vault/Reports/`
- Experiment knowledge: `obsidian-vault/`

Generated run data and raw scraped data are ignored by Git. Curated Markdown reports remain tracked
because they are part of the review set.

## Security and operating rules

- Secrets are loaded only from environment files and are never printed.
- Telegram access must use pairing or `TELEGRAM_ALLOWED_USERS`; open access is not production-safe.
- Influencer outreach is always draft-only and has no sending implementation.
- Financial marketing must not promise profit, certainty, or risk-free outcomes.
- Advertisements must include the configured risk disclaimer.
- Actor calls consume Apify credits; use bounded result limits during development.

