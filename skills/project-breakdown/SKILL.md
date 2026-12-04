---
name: project-breakdown
description: Use interactive questionnaires to interview the user about an app or software idea, define MVP boundaries and shared domain terminology, and turn the approved plan into an interactive HTML dependency graph with parallel execution waves. Use when the user wants to plan a software project, break down an app idea, or create a task dependency graph.
---

# Project Breakdown & Dependency Graph Generator

Break a rough software idea into tasks an AI coding agent can implement in one focused session. Follow these four phases in order. Wait for confirmation of the work areas before drafting tasks, and wait for explicit approval of the task plan before generating files.

## Phase 1 — Interview and define the MVP

Read the user's initial description and any relevant project context. Prepare a questionnaire of 4–6 concise questions about the biggest unresolved decisions. Run one or two rounds and carry forward answers already given.

The assistant in the user's active chat owns the interview. It must open each questionnaire directly in that chat and receive the answers there. Never delegate questionnaire delivery or answer collection to a subagent, background task, or separate chat.

Use a foreground interactive user-input tool when available. Prefer a blocking questionnaire tool in modes that provide one. If the tool returns immediately, keep the current turn active and wait for the user's reply before sending a final response, opening another batch, or moving to the next phase. Group related questions within the tool's limit and wait for each batch before opening the next. Offer 2–3 concrete, project-specific suggested answers per question, within the tool's limits. Put a recommendation first when the context supports one. End each question with the tool's built-in custom or free-text option so the user can give a different answer, elaborate on a suggestion, or add context. When the tool already provides free text, leave it to the tool and mention in the question that the user can use it to add context. If the interactive tool cannot accept a custom response, use the chat fallback for that question.

In a chat questionnaire, list the suggested choices first and end each question with “Custom — give your own answer or add context to a choice.”

If the current chat cannot open and keep an interactive questionnaire available for the user to answer, post the unanswered questions as a single numbered questionnaire in that chat and resume when the user replies. Carry forward any answers already collected.

Collect the answers before proposing work areas. Use a second questionnaire only if the first leaves material gaps across these topics:

- Target audience, core value, and primary user flow.
- Client framework, backend, database, file storage, hosting, and third-party APIs.
- MVP scope and deferred features. Challenge nice-to-haves, complex authentication providers, and premature optimization unless they serve an essential release need.
- Screens, navigation, and relevant UI states, including handling background jobs and choosing between streaming and polling where applicable.
- Domain terminology. Identify ambiguous or overlapping terms, agree on exact definitions, and use the agreed terms throughout the plan.

## Phase 2 — Confirm work areas

Propose distinct work areas and their repository boundaries where relevant. Shared Domain Contracts, Backend API, Client, and Infrastructure are examples. Ask the user to confirm or adjust the areas before drafting tasks.

## Phase 3 — Review tasks and execution waves

Present a text outline grouped into numbered waves. Give each task an ID, title, work area, estimated scope (Small, Medium, or Large), and prerequisite task IDs (None for Wave 1). Prepare acceptance criteria and relevant domain notes for each task.

Size each task for one focused session, such as a single screen, API contract, or data model. Split tasks that exceed that boundary regardless of their scope label. Check that IDs are unique, prerequisite IDs exist, and every prerequisite is in a strictly earlier wave. Tasks in the same wave must be independent.

Ask the user whether any tasks need splitting, can be removed, or leave screens or components uncovered. Revise the outline until the user explicitly approves it.

## Phase 4 — Generate and check the graph

### Repository plan with Execution Plan

Use this path by default so approved projects can track implementation progress. Use the standalone HTML path when the user explicitly requests a static graph. After outline approval, use the project's chosen plan directory when available. Keep the planner runtime separate from the target project.

Resolve the runtime in this order:

1. Use the `runtime/` directory beside this skill, or a compatible Execution Plan checkout explicitly provided by the user. The runtime must contain `initialize.py`, `serve.py`, `dependency_plan.py`, `repository_plan.py`, and the `dependency-graph.html`, `dependency-graph.css`, and `dependency-graph.js` assets.
2. If the runtime is missing, look for the tagged `v0.2.1` release of `https://github.com/drschille/execution-plan`. Download and extract the tagged source archive into a user-local cache outside the target project, or clone the same tag with `git clone --depth 1 --branch v0.2.1 https://github.com/drschille/execution-plan.git <cache-directory>`. Reuse the cached runtime on subsequent runs. Check the expected files before invoking Python. If the release is unavailable or the download is blocked, ask for a compatible local checkout.
3. Check for Python 3.9 or newer using `python3 --version`. The planner uses only the Python standard library. Preserve the runtime's license and third-party notices when distributing it.

In the commands below, replace `/path/to/execution-plan` with the resolved runtime directory.

1. Save the approved outline as UTF-8 JSON, using the stable task IDs and dependency order from review. Include project name and board title, work areas with hex colors, ordered wave titles, and tasks with IDs, wave numbers, work-area labels, scope, title, acceptance criteria, and prerequisite IDs. Include descriptions and notes when supplied.
2. Run `python3 /path/to/execution-plan/initialize.py /path/to/outline.json /path/to/plan-directory`. Verify that it creates `plan.json` and `tasks/<id>.md`, with all tasks open. The initializer installs this skill under `.agents/skills/` in the target project if absent. Preserve any existing plan if the initializer reports a collision.
3. Link the outline and plan, give the command `python3 /path/to/execution-plan/serve.py --project-dir /path/to/plan-directory`, and name a ready task from Wave 1. Progress is saved by the board into the repository files.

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
