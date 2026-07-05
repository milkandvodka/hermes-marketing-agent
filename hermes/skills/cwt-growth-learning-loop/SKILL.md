---
name: cwt-growth-learning-loop
description: Turn strategy and creative into measurable experiments and capture verified learnings.
version: 1.1.0
author: project assessment
license: MIT
metadata:
  hermes:
    tags: [marketing, growth, experiments, learning-loop, obsidian]
required_environment_variables:
  - name: OPENAI_API_KEY
    prompt: OpenAI-compatible API key
    help: Set the configured provider credential in the project environment.
    required_for: experiment synthesis
---
# Growth Experiment and Learning Loop

Read brand facts, paths, and generation settings from the project configuration referenced by
`CWT_CONFIG_PATH`.

## Procedure

1. Read the latest strategy and creative outputs.
2. Run `python scripts/run_cli.py growth-loop --strategy-file <path> --ad-script-file <path>`.
3. Move approved tests into the configured knowledge base using its experiment template.
4. Once a test reaches its decision rule, record the raw metric source and outcome.
5. Classify the hypothesis as supported, rejected, or inconclusive.
6. Write only verified lessons to the configured learnings location.
7. Propose any skill update in the Kanban comment. Skill changes require human approval.

## Verification

- One variable changes per experiment.
- Every test has a primary metric, guardrail, time or sample limit, and decision rule.
- Inconclusive results do not become learnings.
- No experiment is launched automatically.
