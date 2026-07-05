---
name: cwt-marketing-strategy
description: Build evidence-grounded positioning, competitor research, and a configured marketing roadmap.
version: 1.1.0
author: project assessment
license: MIT
metadata:
  hermes:
    tags: [marketing, strategy, competitor-research]
required_environment_variables:
  - name: OPENAI_API_KEY
    prompt: OpenAI-compatible API key
    help: Set the configured provider credential in the project environment.
    required_for: structured strategy synthesis
---
# Marketing Strategy

Read brand facts, paths, and generation settings from the project configuration referenced by
`CWT_CONFIG_PATH`.

## Procedure

1. Read `HERMES.md` and the project configuration.
2. For competitor research, use Hermes web or browser tools. Record source URL, access date, observed
   claim, offer, pricing, CTA, and evidence strength. Do not infer traffic or sales.
3. Save verified competitor evidence under the configured raw-artifact path.
4. Run `python scripts/run_cli.py strategy --competitor-file <path>`.
5. Inspect the generated JSON and corresponding knowledge-base report.
6. Confirm unsupported competitor beliefs are labeled as assumptions.

## Verification

- The strategy contains ICPs, positioning, competitors, channel priorities, roadmap, metrics, risks,
  and assumptions requiring validation.
- Every factual competitor claim has a source URL in the input evidence.
- The output contains no profit guarantee or invented product metric.
