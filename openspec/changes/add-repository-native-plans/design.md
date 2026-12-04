# Design

## Context

The Python initializer creates a SQL snapshot and project metadata. The loopback service serves one HTML file with inline CSS, JavaScript and Phosphor assets. Its plan event stream refreshes connected views, and the SQL writer rejects saves when the snapshot revision changes.

## Goals / Non-Goals

**Goals**

- Keep the standard-library Python runtime and browser entry point.
- Make the JSON and Markdown plan readable and reviewable in Git.
- Keep one shared browser implementation across bundled and project layouts.

**Non-goals**

- SQL conversion, agent launching, direct agent writes that bypass the service as a concurrent editing protocol, and distributed or offline collaboration.

## Decisions

1. Define a versioned JSON format and deterministic Markdown sections. Include narrative task details in Markdown and stable identifiers, board ordering, prerequisites and completion in JSON. Validate before publication. Stage initialization and clean up only files created by a failed initialization.
2. Select the repository format when `plan.json` is present and retain the existing SQL path for directories already using it. Surface invalid repository plans through the existing error flow. Preserve the current SQL route for the checked-in MVP tracker and existing Tempo installs.
3. Use narrow task patches through the service. Send the base value for each changed field and compare against the latest validated data while serializing writes across cooperating service writers. Treat an already saved identical value as a successful retry. Reject a conflicting request before writing. Use atomic file replacement and keep completion and Markdown edits as separate save operations so each operation has a single durable file target. Refresh through the existing event stream using a revision that incorporates JSON and task file contents.
4. Extract the current HTML, CSS and JavaScript and retain the embedded Phosphor assets in the bundled template. Document the layout hooks shared JavaScript needs. Read asset overrides from explicitly configured repository-relative paths and serve them on fixed routes. Validate that resolved paths stay inside the project, including symlinks. Treat the layout as trusted repository code and render Markdown as data with raw HTML disabled. Keep the loopback host and write-origin checks.
5. Keep optional layout, stylesheet and agent assignment settings in repository configuration. Agent values identify a preferred agent by task or work area. The breakdown workflow produces the initializer's outline and continues through the existing CLI.

## Risks / Trade-offs

- Concurrent writers must use the service to receive conflict protection. Git merges and direct file edits remain ordinary repository operations. The board reloads valid file changes and keeps its last valid view during invalid intermediate states.
- A custom layout can omit JavaScript hooks. Document the required hooks and report missing hooks clearly.
- A JSON completion file can still produce Git conflicts across branches. Shared-service saves and Git merges have separate boundaries.

## Migration Plan

Ship the new initializer and board support alongside the existing SQL reader and writer. Existing plans keep their data and can continue using the current entry point. During rollback, repository plans remain available as JSON and Markdown and can be reopened with a compatible runtime.
