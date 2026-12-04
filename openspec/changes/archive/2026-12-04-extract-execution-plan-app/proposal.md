# Proposal

## Why

Tempo's execution-plan board now has a reusable runtime, but its project branding, task data, and legacy import are still bound to Tempo. A standalone app lets other projects start with their own approved plan and use the same persistence and live updates.

## What Changes

- Extract the board and Python runtime into an `execution-plan/` subproject.
- Add an initializer that turns approved project metadata and task data into a fresh plain-text SQLite snapshot with all tasks incomplete.
- Keep Tempo's plan, existing completion, local launch URL, and legacy import working with the extracted runtime.
- Publish an independent open-source GitHub repository from a clean export of the subproject, with a fictional sample, tests, and setup instructions. The proposed repository name is `execution-plan` and the proposed license is MIT, subject to the publisher confirming licensing and ownership.

## Capabilities

### New Capabilities

- `standalone-execution-plan` — initialize and run independent execution plans using the same local runtime.

### Modified Capabilities

## Impact

Affects the graph, its Python launcher, the project overview, and the skill's future generation phase. Publishing uses a separate repository with fresh history. Tempo's application code, source history, and actual plan data stay in the Tempo repository.
