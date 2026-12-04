# Execution plan board Specification

## Purpose

Let developers inspect dependencies and track progress in a local browser board they can customize per project.

## Requirements

### Requirement: Show task details and readiness

The board SHALL show waves, task details from Markdown, prerequisite links and open or done completion. An open task SHALL be ready when all of its prerequisites are done. Icon-only edit and close controls SHALL have accessible names.

#### Scenario: Unlock a dependent task

- **WHEN** a developer completes the last open prerequisite from the board
- **THEN** the dependent task becomes ready and progress persists after the service restarts

### Requirement: Support project board configuration

The board SHALL serve separate HTML, CSS and JavaScript assets and support repository-local HTML and CSS overrides with shared browser behavior. It SHALL display the configured agent assignment, using a task assignment before its work-area default.

#### Scenario: Apply repository overrides

- **WHEN** a project supplies a compatible layout and stylesheet and defines task and work-area assignments
- **THEN** the board uses those assets and shows the task-specific agent wherever the assignments overlap

#### Scenario: Use the default board

- **WHEN** the project has no overrides
- **THEN** the board uses its bundled layout, styles and Phosphor icons without internet access

### Requirement: Preserve independent saves and conflicting drafts

The local service SHALL preserve concurrent updates to different tasks and SHALL report a conflict when a save changes a field that another client changed from the same base. The board SHALL retain the draft and show the current saved values for review.

#### Scenario: Complete different tasks concurrently

- **WHEN** two clients of one service complete different tasks from the same plan revision
- **THEN** both completions persist and appear in connected views

#### Scenario: Save a conflicting edit

- **WHEN** a client submits a different value for a field already changed by another client since its base
- **THEN** the saved value is preserved and the board retains the draft and explains the conflict

### Requirement: Refresh connected views

The board SHALL adopt valid saved changes without a manual refresh, preserve unsaved edits and retain the last valid view when plan data is temporarily unavailable.

#### Scenario: Recover after an invalid file edit

- **WHEN** a repository file becomes invalid and is later corrected
- **THEN** the board indicates the interruption and adopts the corrected plan without losing an open draft

### Requirement: Keep existing SQL plans usable

The existing SQL board entry point SHALL continue to display and save existing plans using their SQL snapshots.

#### Scenario: Open a previously initialized plan

- **WHEN** the service opens a directory containing an existing SQL plan
- **THEN** its saved tasks and progress remain available through the board
