# Proposal

## Why

Execution Plan currently ships as Python source. Users should be able to initialize a project and open its local board through the project-breakdown skill or a terminal install, without requiring Developer ID signing for the first release.

## What Changes

- Publish a versioned, self-contained `execution-plan` command for Linux x86-64 with the board assets on GitHub. Publish the matching source archive for macOS.
- Let the standalone project-breakdown skill reuse a compatible installation or provision a pinned release. On Linux it downloads the executable. On macOS it can cache the source when a compatible Python is present or guide the user to Homebrew.
- Provide a Homebrew tap that installs the versioned source and manages Python. Let its initializer install the pinned project-breakdown skill and start the loopback board.
- Preserve project data and existing skill customizations across both paths.

## Capabilities

### New Capabilities

- `execution-plan-distribution` covers executable releases, skill bootstrap, Homebrew installation and the shared command workflow.

### Modified Capabilities

## Impact

The standalone repository gains a CLI entry point, release builds and installation instructions. The project-breakdown skill moves to the executable workflow. A separate Homebrew tap consumes the published source. Signed standalone macOS downloads are deferred until signing and notarization are available. The existing Python implementation and repository plan format remain usable.
