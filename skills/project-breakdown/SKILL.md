---
name: project-breakdown
description: Interview the user about a software outcome and turn the approved work into a dependency graph with parallel execution waves. Use to plan software projects, changes, and investigations, including work that combines several goals.
---

# Project Breakdown & Dependency Graph Generator

Break software work into tasks an AI coding agent can implement in one focused session. Follow these four phases in order. Wait for confirmation of the work areas before drafting tasks, and wait for explicit approval of the task plan before generating files.

## Phase 1 — Understand the outcome and define scope

Start with the user's description in the request or setup prompt. If the desired outcome is unclear, ask what they want to accomplish. Treat work labels as context and allow a plan to combine goals, such as migrating checkout while reducing failed payments.

- **Outcome** — What should be possible or better when the work is done? An investigation may end with evidence and a decision.
- **Starting point** — What already exists that the work should build on? For existing projects, inspect relevant code, documentation, configuration, and tests before asking questions the repository can answer.
- **Boundaries** — What can change, and what needs to keep working? Include compatibility, dependencies, and transition constraints when they affect scope or sequencing.
- **Evidence** — How will we know the work succeeded? Use checks suited to the goal, such as a working user journey, a regression test, a performance target, or evidence for a decision.

Use these prompts to identify gaps in the request and available project context. Ask only unresolved questions whose answers would change the scope, tasks, sequencing, or acceptance criteria. Carry forward answers already given. If the goal involves a risky transition, establish how to validate each stage and recover from a failed cutover.

The assistant in the user's active chat owns the interview. It must open each questionnaire directly in that chat and receive the answers there. Never delegate questionnaire delivery or answer collection to a subagent, background task, or separate chat.

Use a foreground interactive user-input tool when available. Prefer a blocking questionnaire tool in modes that provide one. If the tool returns immediately, keep the current turn active and wait for the user's reply before sending a final response, opening another batch, or moving to the next phase. Group related questions within the tool's limit and wait for each batch before opening the next. Use free text for open-ended questions. When there are concrete alternatives, offer 2–3 project-specific choices, with a recommendation first when supported by the context. Preserve a free-text answer in either case, using the chat fallback if the tool cannot accept one.

In a chat questionnaire, when suggesting choices, invite the user to give their own answer or add context.

If the current chat cannot open and keep an interactive questionnaire available for the user to answer, post the unanswered questions as a single numbered questionnaire in that chat and resume when the user replies. Carry forward any answers already collected.

Collect the answers before proposing work areas. Use a second questionnaire only if material gaps remain in the outcome, scope, constraints, or evidence of success. Clarify ambiguous domain terms and use the agreed definitions throughout the plan.

## Phase 2 — Confirm work areas

Propose distinct work areas and their repository boundaries where relevant. Shared Domain Contracts, Backend API, Client, and Infrastructure are examples. Ask the user to confirm or adjust the areas before drafting tasks.

## Phase 3 — Review tasks and execution waves

Present a text outline grouped into numbered waves. Give each task an ID, title, short description, work area, estimated scope (Small, Medium, or Large), and prerequisite task IDs (None for Wave 1). Draft each description yourself from the planning conversation and agreed scope. Explain the work and its boundaries in one or two sentences and include it in the outline for review. Prepare verifiable acceptance criteria and relevant domain notes for each task.

Size each task for one focused session, such as a single screen, API contract, or data model. Split tasks that exceed that boundary regardless of their scope label. Check that IDs are unique, prerequisite IDs exist, and every prerequisite is in a strictly earlier wave. Tasks in the same wave must be independent.

Check that the tasks cover the agreed outcome, including compatibility, regression checks, or transition checkpoints where relevant. Ask the user whether any tasks need splitting, can be removed, or leave gaps. Revise the outline until the user explicitly approves it.

## Phase 4 — Generate and check the graph

### Repository plan with Execution Plan

Use this path by default so approved projects can track implementation progress. Use the standalone HTML path when the user explicitly requests a static graph. After outline approval, use the project's chosen plan directory when available. Keep the planner runtime separate from the target project.

Resolve the command using the Bash bootstrap below. Save the code as a temporary script outside the project and invoke it as `bash <bootstrap> <execution-plan arguments>`. Use it first with `--version` before creating project files. It reuses a compatible installed CLI, uses a verified user-local cache, or fetches the pinned release. Ask the user to run the printed Homebrew command if a Mac has neither the CLI nor Python 3.12 or newer.

```bash
#!/usr/bin/env bash
set -euo pipefail

version=0.4.0
base="https://github.com/drschille/execution-plan/releases/download/v$version"
prefix="execution-plan-$version"

if command -v execution-plan >/dev/null 2>&1; then
  installed=$(execution-plan --version 2>/dev/null || true)
  case "$installed" in
    "execution-plan 0.4."*) exec execution-plan "$@" ;;
  esac
fi

python=
case "$(uname -s):$(uname -m)" in
  Linux:x86_64) kind=linux-x86_64 ;;
  Darwin:arm64|Darwin:x86_64)
    kind=source
    for candidate in python3.12 python3; do
      if command -v "$candidate" >/dev/null 2>&1 &&
          "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
        python=$candidate
        break
      fi
    done
    if [[ -z "$python" ]]; then
      printf '%s\n' 'Install the CLI with: brew install drschille/tap/execution-plan' >&2
      exit 1
    fi
    ;;
  *) printf '%s\n' 'No Execution Plan release matches this platform.' >&2; exit 1 ;;
esac

umask 077
parent="${XDG_CACHE_HOME:-$HOME/.cache}/execution-plan/$version"
cached="$parent/$kind"
file="$prefix-$kind.tar.gz"
mkdir -p "$parent"
if [[ ! -f "$cached/.verified" ]]; then
  lock="$cached.lock"
  if ! mkdir "$lock" 2>/dev/null; then
    printf '%s\n' 'Another Execution Plan download is in progress. Retry shortly.' >&2
    exit 1
  fi
  temporary=
  trap 'if [[ -n "$temporary" ]]; then rm -rf -- "$temporary"; fi; rmdir "$lock"' EXIT
  if [[ ! -f "$cached/.verified" ]]; then
    temporary=$(mktemp -d "$parent/.download.XXXXXX")
    curl -fsSL --max-time 120 "$base/SHA256SUMS" -o "$temporary/SHA256SUMS"
    curl -fsSL --max-time 120 "$base/$file" -o "$temporary/$file"
    expected=$(awk -v name="$file" '$2 == name {print $1}' "$temporary/SHA256SUMS")
    if command -v sha256sum >/dev/null 2>&1; then
      actual=$(sha256sum "$temporary/$file")
    else
      actual=$(shasum -a 256 "$temporary/$file")
    fi
    if [[ ! "$expected" =~ ^[0-9a-f]{64}$ || "${actual%% *}" != "$expected" ]]; then
      printf '%s\n' 'Execution Plan release checksum verification failed.' >&2
      exit 1
    fi
    tar -xzf "$temporary/$file" -C "$temporary"
    printf '%s\n' "$expected" >"$temporary/$prefix/.verified"
    mv "$temporary/$prefix" "$cached"
  fi
  if [[ -n "$temporary" ]]; then rm -rf -- "$temporary"; fi
  rmdir "$lock"
  trap - EXIT
fi

if [[ "$kind" == source ]]; then
  exec "$python" "$cached/execution_plan_cli.py" "$@"
fi
exec "$cached/execution-plan" "$@"
```

1. Save the approved outline as UTF-8 JSON. Use the exact field names and value types below. Keep the approved task IDs and prerequisite edges.

   ```json
   {
     "project": {"name": "Example project", "title": "Health endpoint execution plan"},
     "areas": [{"label": "Backend", "color": "#60A5FA"}],
     "waves": ["Foundations"],
     "tasks": [
       {
         "id": "T1",
         "wave": 1,
         "area": "Backend",
         "scope": "S",
         "title": "Add a health endpoint",
         "description": "Expose a lightweight endpoint that reports whether the service is running.",
         "criteria": "- The endpoint returns HTTP 200.\n- A test verifies the response.",
         "requires": []
       }
     ]
   }
   ```

   Wave numbers are one-based indexes into the array of wave title strings. Every ID in `requires` must refer to a task in a strictly earlier wave. If the reviewed waves violate that rule, get approval for the corrected wave assignment before generating the plan. The `area` must exactly match a declared label. Use `S`, `M`, or `L` for `scope`. Include the reviewed `description` on each task as a string. Add `notes` when applicable. Encode lists of criteria or notes as Markdown within a single string.
2. Run `bash <bootstrap> init /path/to/plan-directory --outline /path/to/outline.json --no-serve`. If the CLI rejects the outline, use the error to correct its format and retry before giving the board launch command. Verify that initialization creates `plan.json` and `tasks/<id>.md`, with all tasks open. Preserve an existing plan if the initializer reports a collision. The initializer installs the skill under the target project's `.agents/skills/` directory if absent.
3. Link the outline and plan. If the user started setup with `execution-plan init` or provided a waiting setup URL, the existing server will pick up the plan. Send the user back to the supplied URL, including its port, or tell them to return to their existing setup tab if the URL is unavailable. Treat any launch command printed by `--no-serve` as a fallback for when no server is running. If there is no running setup server, give the user the launch command `execution-plan serve /path/to/plan-directory` for an installed CLI, or `bash <bootstrap> serve /path/to/plan-directory` for a cached runtime and retain the bootstrap script for that command. Name a ready task from Wave 1.

### Standalone HTML graph

Use this path when the user wants a standalone HTML graph.

Create a single file named `dependency-graph.html` in the workspace root. Embed the HTML, CSS, vanilla JavaScript, and SVG needed to open it offline.

- Show the project title, task count, wave count, and a color-coded work-area legend in the header.
- Use numbered columns or swimlanes for the waves. Show each task's ID, title, work-area badge, and scope tag (S, M, or L).
- Draw SVG connectors from prerequisites to dependent tasks. When a task is selected, highlight direct prerequisites with solid amber connectors and direct dependents with dashed light connectors, and dim unrelated cards. Distinguish downstream tasks that are ready from those still waiting on other prerequisites. Include a Reset Selection button.
- Provide a toggleable detail drawer or dialog for acceptance criteria and domain notes.
- Add task completion checkboxes and persist their state in localStorage. Update readiness when completion changes.
- Verify that the rendered tasks and dependencies match the approved outline. Check selection, reset, details, and completion persistence when browser testing is available.

### Default graph style

Use a neutral charcoal canvas, slightly lighter gray cards, off-white text, muted secondary text, subtle borders, and compact spacing. Use a clean sans-serif for titles and body text and monospace for task IDs, scope, status, wave numbers, and progress metrics. Use system fallbacks so typography works offline.

- Put project context, the plan title, a progress bar with completed and ready counts, and the work-area legend in the header. Keep the numbered waves in a horizontally scrollable board with subtle column dividers.
- Assign each work area one accent color. Share it across the legend text and dot, the card's work-area text and dot, and the task ID. Use a CSS custom property to keep these accents consistent.
- Give ready cards a lighter surface, stronger neutral border, subtle left inset, and a high-contrast mint **Ready** badge. Apply this state only to incomplete tasks whose prerequisites are all complete. Recompute it when completion changes. Keep waiting and done states identifiable by text.
- Show dependency connectors for the active selection. Pair amber prerequisites with solid lines and light dependents with dashed lines. Keep readiness badges readable during selection. Retain visible keyboard focus and use the same charcoal surfaces and type hierarchy in the task details dialog.

Link the generated file, explain how to open it in a browser, and recommend a Wave 1 task to start with.
