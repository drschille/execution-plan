# Design

## Context

The current project root holds the browser graph, Python launcher, SQLite snapshot module, tests, and Tempo's live plan data. The graph hard-codes Tempo branding and the task IDs used to decode the old browser export.

## Goals / Non-Goals

- One reusable runtime for Tempo and other projects, with separate project data.
- A reproducible local initialization step suitable for the project-breakdown skill after plan approval.
- An independently runnable public repository. Hosted collaboration and a migration of Tempo's product code are outside this extraction.

## Decisions

- Put reusable code, HTML, tests, and a fictional sample in `execution-plan/`. Let the launcher select the project root independently of the static assets. Keep a thin Tempo launcher at the current entry point and keep its SQL file as the source of truth.
- Read branding and project labels from project data. Keep Tempo's legacy browser keys and ID list in its compatibility layer. Preserve the original file-view export path for storage scoped to that URL.
- Define a documented JSON input for the initializer. Reuse validation and SQL serialization in the runtime. Write a deterministic snapshot with every completion field false, and require a new destination or an empty plan slot.
- Create the public repo from a reviewed allowlist export and a fresh Git root. Include startup and testing commands, a fictional example, and an approved license. Retain relevant third-party notices, including the embedded icon attribution. Resolve the GitHub owner and license before publishing.
- Keep the skill's interview and approval steps intact. Document the initializer as the integration point and let a future skill revision consume the reviewed package.

## Risks / Trade-offs

- Public history can expose material even after files are deleted. Inspect the exported files and staged initial commit for Tempo content, actual plan progress, credentials, and private configuration.
- Two copies of runtime code can drift. Keep the Tempo integration thin and document how the public export relates to the subproject during extraction.

## Migration Plan

Capture a checksum and the task completion state of the current Tempo snapshot before extraction. Verify them afterward, and exercise the current URL and a fresh sample independently. Create the GitHub repository only after the standalone export passes its clean-checkout verification.
