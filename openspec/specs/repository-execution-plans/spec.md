# Repository execution plans Specification

## Purpose

Keep project structure, task details and progress in files that developers and agents can inspect and review in Git.

## Requirements

### Requirement: Store plans as repository files

A repository plan SHALL store versioned project metadata, work areas, waves, task IDs, dependencies and open or done completion in UTF-8 `plan.json`. Each task SHALL have a UTF-8 `tasks/<id>.md` file with its description, acceptance criteria and optional notes.

#### Scenario: Review a plan checkout

- **WHEN** a developer opens a checkout containing a repository plan
- **THEN** the JSON identifies each task and its completion and the Markdown files provide its details

### Requirement: Validate the plan structure

The initializer and service SHALL validate task IDs, declared work areas and waves, prerequisites and required task files. Task IDs MUST be unique and safe as filenames. Prerequisites MUST identify tasks in earlier waves.

#### Scenario: Reject invalid inputs

- **WHEN** an outline has duplicate IDs, unknown prerequisites or prerequisites in the same or a later wave
- **THEN** initialization reports the invalid input and leaves the destination without a partial plan

#### Scenario: Reject a missing task file

- **WHEN** a plan references a task whose Markdown file is missing
- **THEN** the service reports an invalid plan and preserves the last valid board state if one was loaded

### Requirement: Initialize from an approved breakdown

The CLI SHALL create a plan from a structured outline with every task open and SHALL preserve existing plan files. The breakdown skill SHALL produce a compatible outline after approval, initialize it with the CLI and provide the board launch command.

#### Scenario: Initialize and open the board

- **WHEN** the CLI receives a valid approved outline and an available destination
- **THEN** it creates the JSON and Markdown files and the board displays the approved tasks with readiness derived from prerequisites

#### Scenario: Protect an existing plan

- **WHEN** initialization targets a destination with existing plan files
- **THEN** it reports the collision and preserves the existing files
