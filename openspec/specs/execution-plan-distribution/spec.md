# Execution Plan distribution Specification

## Purpose

Let users start a local Execution Plan board through an agent skill or a terminal installation on supported platforms.

## Requirements

### Requirement: Publish a self-contained CLI

Each release SHALL provide a versioned Linux x86-64 executable archive with the board assets and a SHA-256 checksum. The command SHALL run without a system Python installation and expose its version.

#### Scenario: Start from a release archive

- **WHEN** a user extracts the Linux x86-64 archive on a supported Linux host without Python
- **THEN** the executable reports its version and can initialize and serve a plan

### Requirement: Bootstrap from the project-breakdown skill

The skill SHALL reuse a compatible CLI on PATH or in its user-local cache. Otherwise it SHALL verify and cache the pinned Linux x86-64 executable, or on macOS verify and cache the pinned source archive when compatible Python is installed. It SHALL give the Homebrew command when a Mac has neither a compatible CLI nor Python.

#### Scenario: Bootstrap Linux from the skill

- **WHEN** the installed skill has an approved outline on Linux x86-64 and the host has no CLI
- **THEN** it verifies and caches the executable outside the project and initializes the approved plan

#### Scenario: Bootstrap macOS with Python

- **WHEN** the installed skill has an approved outline on macOS, compatible Python is present and no compatible CLI is available
- **THEN** it verifies and caches the source archive outside the project and runs the shared CLI through the installed interpreter

#### Scenario: Start from a Mac without a CLI or Python

- **WHEN** the skill is ready to initialize on macOS and neither a compatible CLI nor Python is available
- **THEN** it provides the Homebrew install command and retains the approved outline for the next run

#### Scenario: Reject an invalid or unsupported download

- **WHEN** a matching artifact is unavailable or its download fails verification
- **THEN** the skill reports the reason before executing the artifact or writing plan files

### Requirement: Install the CLI through Homebrew

A public Homebrew source formula SHALL install the versioned GitHub source and verify its checksum. It SHALL manage the Python dependency and expose the same CLI on PATH, with the same initialization and serving behavior.

#### Scenario: Install and initialize

- **WHEN** a user installs the formula and runs the initializer with an approved outline
- **THEN** the command creates the repository plan, installs the skill and prints the URL of the running local board

### Requirement: Initialize or prepare a project from the terminal

The initializer SHALL install the matching skill in the project and preserve an existing copy. With an approved outline, it SHALL create a plan. Without an outline or existing plan, it SHALL provide a local setup page with instructions for using the installed skill. It SHALL start a loopback server by default and offer an option to exit without serving.

#### Scenario: Begin without an outline

- **WHEN** a user runs the initializer in a fresh project without an outline
- **THEN** it installs the skill, opens a plan-free setup flow and prints the setup URL
- **AND** the setup flow can show the board once the approved outline is initialized in that location

#### Scenario: Reopen a project

- **WHEN** a user initializes a directory with an existing plan and no replacement outline
- **THEN** the command preserves the plan and serves the existing board

#### Scenario: Leave the server stopped

- **WHEN** the initializer runs with the no-serve option
- **THEN** it prepares the project and prints how to start the local server later
