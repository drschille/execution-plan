# Design

## Context

The public v0.2.1 release ships Python source. The initializer already writes JSON and Markdown and installs a pinned project skill under `.agents/skills/`. The server already provides a local board with project-specific overrides.

## Goals / Non-Goals

**Goals**

- Give agents and terminal users the same executable and command contract.
- Keep the existing Python implementation and plan format.
- Make common runs offline after installation.

**Non-goals**

- Hosted boards, background services, and a language migration.
- Windows executables and signed macOS executables in the first release.

## Decisions

1. Ship the shared `execution-plan` CLI in the source release and a self-contained Linux x86-64 executable built with PyInstaller. Keep the native macOS development builds for future signing work. The macOS user path runs the same Python CLI under Homebrew-managed or already installed Python 3.12 or newer.
2. Publish the source archive and Linux executable archive with SHA-256 values. The skill reuses a compatible PATH command or a verified cache entry. For a new install it pins and verifies the Linux executable or macOS source. A Mac without compatible Python and without the CLI receives the Homebrew install command. The skill preserves the approved outline while the user installs it.
3. Use a public `drschille/homebrew-tap` formula that pins the source archive checksum, declares its Python dependency and installs a launcher for the shared CLI. Publish the tap update after the source and executable artifacts pass their smoke tests.
4. `execution-plan init [directory] [--outline FILE] [--no-serve]` defaults to the current directory. Fetch and verify the release-matched skill on first use when the project lacks it, and retain a bundled canonical copy for offline use. Preserve existing skill content and keep the existing project-root discovery behavior. A failed skill transfer or invalid outline must leave the existing project data intact.
5. `init` starts a foreground loopback server and prints its URL. With no outline and no plan, serve a setup page with the skill invocation and target path. It refreshes to the board when an approved plan appears. The agent uses `init --outline FILE --no-serve` when serving separately or when the setup server is already open. With an existing plan and no outline, serve the board directly. If a port is unavailable, report the conflict and how to choose another port. Keep browser auto-opening opt-in.

## Risks / Trade-offs

Verify each archive on a clean runner and keep the tap and skill release pins in step. A first-time macOS user without Python or a CLI needs Homebrew. A missing network connection can block first use on an uncached machine. Signing and notarization are prerequisites for a later standalone macOS release.

## Migration Plan

Publish the executable alongside the source distribution. Existing plans open with the new `serve` command. Projects that already have a customized skill keep it when running `init`.
