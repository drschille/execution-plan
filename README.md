# Execution Plan

A local browser board for planning work in waves. See what is ready, trace its prerequisites, edit task details, and commit progress alongside the project.

## Distribution plan

The [project-breakdown skill](skills/project-breakdown/SKILL.md) can be installed on its own.
It uses an available runtime or downloads the pinned GitHub release to a local
cache. Project data stays in the destination repository.

Publish the standalone runtime from the public `drschille/execution-plan`
repository as a tagged GitHub release. The skill can download or clone the
same pinned tag into a user-local cache if its bundled runtime is missing.
Verify the skill download and standalone runtime from clean directories before publishing a release. A Homebrew tap can be added later
as an optional terminal installation method.

## Install the CLI

On macOS, install from the Homebrew tap. Homebrew supplies Python 3.12.

```sh
brew install drschille/tap/execution-plan
execution-plan init ./planning
```

Open the loopback URL printed by the CLI. With no outline, the setup page
points to the project-breakdown skill installed in the target repository.
Pass `--outline outline.json` to initialize an approved plan directly.
Use `execution-plan serve ./planning` to reopen it.

On Linux x86-64, unpack the matching executable archive from
[GitHub Releases](https://github.com/drschille/execution-plan/releases) after
checking it against `SHA256SUMS`. Run the extracted `execution-plan` command.
The project-breakdown skill can also fetch and cache the release.

## Run the sample

Clone or download this repository. With Python 3.9 or later on macOS or Linux, run these commands in the checkout. No packages are required.

```sh
python3 initialize.py examples/community-garden.json ./garden-plan
python3 serve.py --project-dir ./garden-plan
```

Open the loopback address printed by the launcher. Use `--port 8790` if the default port is taken. Keep the launcher running while the board is open.

## Start your own plan

Copy [the sample outline](examples/community-garden.json) and edit it. It has four top-level fields.

| Field | Contents |
| --- | --- |
| `project` | Project `name` and board `title`. `workspace` and `description` are optional. |
| `areas` | Unique work-area `label` values and their six-digit hex `color` values. |
| `waves` | Wave titles in execution order, starting at 1. |
| `tasks` | A unique `id`, numbered `wave`, work-area label in `area`, `scope` of S, M, or L, `title`, `criteria`, optional `description` and `notes`, and prerequisite IDs in `requires`. Prerequisites must belong to earlier waves. |

Save the JSON and run `python3 initialize.py outline.json /path/to/project`. The initializer creates `plan.json` and the task Markdown files in the target directory. Use `--legacy-sql` to create a SQL plan. It starts every task incomplete and refuses to replace an existing plan. For new JSON and Markdown plans, it also installs the project-breakdown skill at `.agents/skills/project-breakdown/SKILL.md` in the containing Git repository, or in the plan directory when there is no Git repository. It preserves an existing skill and uses the release copy included with the CLI, fetching the pinned copy from GitHub when the local copy is unavailable. Run the app with `python3 serve.py --project-dir /path/to/project`. An optional `PROJECT-OVERVIEW.md` in that directory adds a link in the board header.

### Hand off an approved project breakdown

In the project-breakdown skill, request an Execution Plan board or
repository-tracked progress. After approving the task outline, save it as JSON
using the fields above. From the Execution Plan checkout, point the initializer
and board at the same project directory:

```sh
python3 initialize.py /path/to/approved-outline.json /path/to/plan-directory
python3 serve.py --project-dir /path/to/plan-directory
```

Commit the initialized `plan.json` and `tasks/` directory to the project
repository. The browser saves completion in JSON and edits narrative task details
in Markdown. The board renders paragraphs, bullet lists, emphasis, and inline code.
Task titles and dependency changes can be reviewed as edits to `plan.json`.

## Use the board

Click a card to trace its immediate prerequisites and dependents. Double-click it for details and editing. Check a task off to update downstream readiness. Connected views of the same plan update automatically. If someone saves a newer version of a task while you are editing it, the app keeps your draft and asks you to review the saved version.

For an existing SQL plan, the SQL file is the source of truth for tasks and progress. Commit it and the project metadata to keep a record of changes. To inspect the snapshot with the SQLite CLI, run `sqlite3 :memory: '.read dependency-graph.sql' 'SELECT id, title, complete FROM tasks ORDER BY position;'` from the project directory.

The service binds to loopback and keeps data on the machine running it. Use a different project directory for an independent plan. The test suite uses disposable snapshots.

## Run the tests

```sh
python3 -m unittest discover
```

## License

The app is MIT-licensed. See [LICENSE](LICENSE) and the [third-party notices](THIRD-PARTY-NOTICES).

## Repository plan format

A version 1 repository plan has a UTF-8 `plan.json` with `version`, `project`,
`areas`, `waves`, and `tasks`. Each task stores its ID, title, work-area label,
numbered wave, scope, prerequisite IDs, and a boolean `complete`. Task IDs use
ASCII letters, digits, hyphens, and underscores, start with a letter or digit,
and are unique regardless of case. Prerequisites must refer to earlier waves.

Every task has a UTF-8 `tasks/<id>.md` file with the reserved headings
`# Description`, `# Acceptance criteria`, and optional `# Notes`.
The acceptance criteria must contain text. Commit the JSON and Markdown
files to retain the plan and progress together.

The repository plan API accepts a patch for one task at a time. Include the
`revision` and `task_id` from `GET /api/plan`, plus `base` and `changes`
objects holding the original and proposed values. Send JSON to `POST /api/plan`
with the board's loopback origin. Send Markdown details separately from
title or completion because they live in different files.

### Customize the board

Add an optional `plan-config.json` next to `plan.json`. For example:

```json
{
  "layout": "board/layout.html",
  "stylesheet": "board/theme.css",
  "agents": {
    "areas": {"Garden preparation": "planning-agent"},
    "tasks": {"G1": "survey-agent"}
  }
}
```

Start a custom layout by copying `dependency-graph.html`. Keep its element IDs,
form fields, dialog elements, and Phosphor symbols, plus the links to
`dependency-graph.css` and `dependency-graph.js`. The shared script binds to those
elements. The service resolves the HTML and CSS overrides within the plan
directory and serves them on the standard board routes. Omit either override
to use the corresponding bundled asset. Only run layouts from repositories you
trust, as the browser treats a layout as site code. Agent assignments are
displayed on task cards, with task assignments taking precedence.

The service accepts independent updates even when another client has saved a
newer revision. A differing saved value for an edited field returns HTTP 409.
A retry with the same proposed value succeeds. Direct Git or file edits do
not participate in the service's write lock.

## Shared CLI from source

Run `python3 execution_plan_cli.py --version` to check the CLI version.
Use `python3 execution_plan_cli.py init /path/to/plan --outline outline.json`
to initialize a plan and start its foreground loopback server. Omit the outline to install the skill and open a setup page, or serve the existing plan if present. Use `--no-serve` to prepare files and exit, `--port` to change the port, and `--open` to open the browser. Use `python3 execution_plan_cli.py serve /path/to/plan` to start the server separately. The CLI returns 0 on success, 1 for an operational error such
as an invalid outline or existing plan, and 2 for invalid command syntax.

## Build a development executable

On a supported native host, use Python 3.12 to build and smoke-test a
self-contained executable:

```sh
python3 -m pip install -r release/requirements.txt
python3 release/build-executable.py /tmp/execution-plan-build
python3 release/smoke-executable.py /tmp/execution-plan-build/execution-plan
```

The smoke test runs the executable with an empty PATH. It verifies version
reporting, project skill installation, and the transition from setup to the
running board. The standalone repository's build workflow produces development builds for macOS arm64, macOS x86-64 and Linux x86-64. Public releases use a Linux executable and a macOS source formula.
A public macOS release needs Developer ID signing and notarization.
