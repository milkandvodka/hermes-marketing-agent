---
type: dashboard
project: CrowdWisdomTrading Marketing Agent
tags:
  - cwt-marketing
  - dashboard
---
# Marketing Command Center

This vault is the durable, human-reviewable output surface for the Hermes marketing team. Native
Hermes Kanban remains the task source of truth; this vault stores research, reports, experiments, and
verified learnings.

## Agent outputs

- [[Reports/Strategy/README|Strategy and competitor research]]
- [[Reports/Ads/README|Ads intelligence and scripts]]
- [[Reports/Influencers/README|Influencer research and outreach drafts]]
- [[Reports/Experiments/README|Growth experiment backlog]]

## Operating loop

1. Hermes Kanban assigns a scoped task to a named profile.
2. The worker runs deterministic Python tools and validates JSON output.
3. The tool mirrors the artifact into this vault.
4. A human reviews claims, outreach, and experiment launch decisions.
5. Completed experiments create verified notes under [[Learnings/README|Learnings]].

## Product source data

- Product files matched by the patterns in `config/project.json`
- Public brand facts and website configured in `config/project.json`
