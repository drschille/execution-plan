# Execution Plan

A local browser board for planning work in waves. See what is ready, trace its prerequisites, edit task details, and commit progress alongside the project.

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
| `tasks` | A unique `id`, numbered `wave`, work-area label in `area`, `scope` of S, M, or L, `title`, `criteria`, optional `notes`, and prerequisite IDs in `requires`. Prerequisites must belong to earlier waves. |

Save the JSON and run `python3 initialize.py outline.json /path/to/project`. The initializer creates `execution-plan.json` and `dependency-graph.sql` in the target directory. It starts every task incomplete and refuses to replace an existing plan. Run the app with `python3 serve.py --project-dir /path/to/project`. An optional `PROJECT-OVERVIEW.md` in that directory adds a link in the board header.

## Use the board

Click a card to trace its immediate prerequisites and dependents. Double-click it for details and editing. Check a task off to update downstream readiness. Connected views of the same plan update automatically. If someone saves a newer version of a task while you are editing it, the app keeps your draft and asks you to review the saved version.

The SQL file is the source of truth for tasks and progress. Commit it and the project metadata to keep a record of changes. To inspect the snapshot with the SQLite CLI, run `sqlite3 :memory: '.read dependency-graph.sql' 'SELECT id, title, complete FROM tasks ORDER BY position;'` from the project directory.

The service binds to loopback and keeps data on the machine running it. Use a different project directory for an independent plan. The test suite uses disposable snapshots.

## Run the tests

```sh
python3 -m unittest discover
```

## License

The app is MIT-licensed. See [LICENSE](LICENSE) and the [third-party notices](THIRD-PARTY-NOTICES).
