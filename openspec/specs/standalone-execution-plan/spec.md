# Standalone execution plan Specification

## Purpose

Let projects initialize and run independent execution boards from their own task data using a reusable local app.

## Requirements

### Requirement: Initialize a fresh project plan

The standalone app SHALL initialize a project-local SQL snapshot from supplied project metadata, work areas, waves, and tasks. It SHALL validate task IDs and prerequisites, initialize completion to false, and refuse to overwrite an existing plan during initialization.

#### Scenario: Create an independent plan

- **WHEN** a user initializes a plan from valid project data
- **THEN** the board shows the supplied project and tasks, zero completed tasks, and readiness derived from dependencies

#### Scenario: Protect an existing plan

- **WHEN** initialization targets a directory with a saved SQL snapshot
- **THEN** it reports that a plan exists and preserves the file

### Requirement: Run independently of Tempo

The packaged app SHALL run locally with Python and its standard library. It SHALL keep plan snapshots isolated by project and support the existing graph, persistence, and live update behavior.

#### Scenario: Run from a clean checkout

- **WHEN** a user follows the public repository's setup instructions
- **THEN** the sample board runs without access to the Tempo repository and saves progress to its own SQL snapshot

### Requirement: Preserve the existing Tempo plan

Moving the runtime SHALL preserve Tempo's saved tasks and completion and retain an entry point for its current board and supported legacy import.

#### Scenario: Upgrade Tempo's graph

- **WHEN** the extracted runtime serves the existing Tempo checkout
- **THEN** the board shows the previously saved task data and completion and updates on a valid snapshot change
