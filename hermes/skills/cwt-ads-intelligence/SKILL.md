---
name: cwt-ads-intelligence
description: Research configured ad sources, rank observable success proxies, extract pains and concepts, and create compliant scripts.
version: 1.1.0
author: project assessment
license: MIT
metadata:
  hermes:
    tags: [marketing, ads, apify, creative]
required_environment_variables:
  - name: APIFY_TOKEN
    prompt: Apify API token
    help: https://console.apify.com/account/integrations
    required_for: advertisement research
  - name: OPENAI_API_KEY
    prompt: OpenAI-compatible API key
    help: Set the configured provider credential in the project environment.
    required_for: analysis and script generation
---
# Advertisement Intelligence

Read actors, queries, lookback rules, scoring weights, brand facts, product paths, and output paths
from the project configuration referenced by `CWT_CONFIG_PATH`.

## Procedure

1. Run `python scripts/run_cli.py scrape-ads` from the configured project workspace.
2. Inspect the generated selected-ad JSON. Confirm each record meets the configured lookback rule and
   contains `score_evidence`.
3. Treat `success_score` only as the configured prioritization proxy. Never call it conversion
   performance.
4. Run `python scripts/run_cli.py analyze-ads <selected-ad-path>`.
5. Run `python scripts/run_cli.py create-ad --analysis-file <analysis-path>`.
6. Review the JSON outputs and knowledge-base reports before completing the Kanban card.

## Loop

If an actor schema changes, retain the raw item, identify the missing field mapping, update the
normalizer and contract test, rerun once, then block with evidence if the second run still fails.

## Verification

- Selected advertisements are saved to JSON with selection evidence.
- Analysis covers pain, desired outcome, hook, promise, mechanism, proof, offer, CTA, and compliance.
- The script cites configured product data and includes the configured risk disclaimer.
