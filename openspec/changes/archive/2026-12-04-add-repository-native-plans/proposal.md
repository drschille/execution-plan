# Proposal

## Why

The standalone board tracks progress today in a SQL snapshot. A repository-native plan should let developers and coding agents start from an approved breakdown and keep task details and completion in files they can review in Git.

## What Changes

- Initialize new plans from approved outlines as JSON and per-task Markdown.
- Load and save those plans through the loopback board, with dependency-derived readiness and conflict handling across concurrent clients.
- Extract the existing board template, CSS and JavaScript. Support repository-specific HTML and CSS and record agent assignments.
- Update the breakdown skill workflow to hand an approved outline to the initializer.

## Capabilities

### New Capabilities

- `repository-execution-plans` covers the JSON and Markdown contract, initialization and skill handoff.
- `execution-plan-board` covers rendering, customization, durable saves and live updates for the repository format.

### Modified Capabilities

## Impact

The standalone Python app, browser assets, breakdown skill workflow, documentation and tests are affected. Existing SQL plans can still be opened through their current entry point. MVP scope covers new plans, shared-service concurrency and agent assignments. SQL conversion, CRDT collaboration and launching agents are deferred.
