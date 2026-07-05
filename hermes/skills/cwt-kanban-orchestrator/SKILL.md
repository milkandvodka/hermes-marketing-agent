---
name: cwt-kanban-orchestrator
description: Decompose configured marketing goals into linked native Hermes Kanban work.
version: 1.1.0
author: project assessment
license: MIT
metadata:
  hermes:
    tags: [marketing, kanban, orchestration, multi-agent]
---
# Kanban Orchestrator

Use native Hermes Kanban tools. Do not perform specialist work yourself.

Read cards, dependencies, assignees, skills, workspace, and runtime limits from the configured Kanban
definition. Confirm each assignee exists before dispatch. Surface authentication blocks; do not retry
credential failures.

The orchestrator finishes only after every child is done or explicitly blocked. Report task IDs,
statuses, artifact paths, validation evidence, limitations, and remaining human approvals.
