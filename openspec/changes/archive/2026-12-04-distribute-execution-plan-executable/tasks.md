# Tasks

## 1. Shared command and first-run setup

- [x] 1.1 Add `execution-plan --version`, `init` and `serve` using the existing plan operations. Verify valid and invalid outline handling, existing-plan protection and documented exit codes.
- [x] 1.2 Install the release-matched skill during CLI setup, with verified download and bundled fallback. Verify installation at the Git root, preserved custom copies and offline initialization.
- [x] 1.3 Add the first-run setup page, foreground server, port selection and `--no-serve`. Verify a pending setup becomes a board when a plan appears, an existing board can reopen and the server stays on loopback.

## 2. Executable packaging and installation paths

- [x] 2.1 Build a Linux x86-64 executable with embedded board assets and skill. Verify initialization and board serving in an isolated environment without Python on PATH.
- [x] 2.2 Package the versioned Linux executable and source archives with checksums. Verify both final artifacts against their expected digests before publishing.
- [x] 2.3 Update the skill to reuse an installed CLI, bootstrap Linux from the executable, and bootstrap macOS from source with compatible Python. Verify cache reuse, checksum rejection and the Homebrew handoff on a Mac without Python.
- [x] 2.4 Add a Homebrew source formula and terminal quickstart. Verify Homebrew supplies Python and that its installed CLI can initialize, serve and reopen a project.

## 3. Release verification

- [x] 3.1 Publish the verified GitHub assets and matching tap update. From clean environments, verify Linux skill bootstrap and macOS Homebrew-first and Python-source setup against the public release, including a fresh project without an outline and one with an approved outline.
