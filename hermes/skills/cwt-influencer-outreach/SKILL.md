---
name: cwt-influencer-outreach
description: Discover and qualify niche creators using configured thresholds and draft evidence-based cold outreach.
version: 1.1.0
author: project assessment
license: MIT
metadata:
  hermes:
    tags: [marketing, influencers, outreach, apify]
required_environment_variables:
  - name: APIFY_TOKEN
    prompt: Apify API token
    help: https://console.apify.com/account/integrations
    required_for: public creator discovery
  - name: OPENAI_API_KEY
    prompt: OpenAI-compatible API key
    help: Set the configured provider credential in the project environment.
    required_for: personalized draft generation
---
# Influencer Discovery and Outreach

Read platform actors, queries, qualification thresholds, brand facts, and paths from the project
configuration referenced by `CWT_CONFIG_PATH`.

## Procedure

1. Run `python scripts/run_cli.py find-influencers` from the configured project workspace.
2. Validate each result clears the configured audience threshold and has direct niche evidence.
3. Remove duplicates by platform and handle. Do not merge similarly named creators without proof.
4. Run `python scripts/run_cli.py draft-outreach <influencer-path>`.
5. Check each personalization statement against its source record.
6. Save drafts for human approval. Do not send, schedule, or upload messages.

## Verification

- Every creator clears the configured threshold and has a public profile URL.
- Evidence, niche relevance, contactability, and outreach score are present.
- The first message asks for an honest opinion, not immediate promotion.
- Output status is `draft_only`.
