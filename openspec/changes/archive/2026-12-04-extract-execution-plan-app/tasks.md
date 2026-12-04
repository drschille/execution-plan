# Tasks

## 1. Extraction and initialization

- [x] 1.1 Extract the shared graph, persistence, and live update runtime into the subproject. Verify Tempo's original launcher and legacy export flow still work and its saved SQL checksum and completion values are preserved.
- [x] 1.2 Add project metadata and the initializer with a fictional example. Verify zero completion on first launch, rejection of invalid dependencies and existing destinations, and isolation between two project instances.

## 2. Standalone release

- [x] 2.1 Document installation, initialization, editing, storage, and testing. Verify the allowlisted export runs from a clean directory without the Tempo checkout and includes the required third-party notices.
- [x] 2.2 Confirm GitHub owner, available repository name, and licensing authority. Review the staged public export for private data and create and push the new public repository. Verify public visibility, the initial commit contents, and clean-checkout startup from GitHub.
