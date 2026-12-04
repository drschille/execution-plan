# Tasks

The EP IDs match the approved MVP board and retain its dependency order.

## 1. Format and asset extraction

- [x] 1.1 EP-01 Define and document the versioned JSON and Markdown format. Verify valid round trips and rejection of invalid IDs, waves, prerequisites and missing Markdown.
- [x] 1.2 EP-02 Extract the board HTML, CSS and JavaScript. Verify the default board serves each asset, retains Phosphor icons and supports selection, task details and completion on an existing SQL plan.

## 2. Initialization and service

- [x] 2.1 EP-03 Initialize new plans from a validated outline and document the CLI. Verify all tasks start open, partial initialization is cleaned up and collisions preserve existing files.
- [x] 2.2 EP-04 Add repository-format reads, narrow writes and live revisions to the service. Verify persistence after restart, recovery after an invalid file edit and continued SQL support.
- [x] 2.3 EP-05 Implement and document the layout and stylesheet hooks and agent assignment precedence. Verify defaults, working overrides and rejection of asset paths that escape the repository.

## 3. Progress and skill integration

- [x] 3.1 EP-06 Implement field-based conflict validation under a write lock. Verify two clients can update independent tasks, matching retries succeed and divergent writes preserve the first saved value.
- [x] 3.2 EP-07 Connect the board to Markdown details, task-scoped saves and live readiness. Verify that a conflicting edit retains the draft, reports saved values and allows review before resubmission.
- [x] 3.3 EP-08 Update the breakdown skill handoff and document its destination and launch command. Verify a sample approved outline initializes successfully using the documented flow.

## 4. End-to-end verification

- [x] 4.1 EP-09 Initialize a disposable Git repository and verify the default and customized layouts, concurrent completion in two sessions, conflict review, readiness, restart and a readable Git diff.
