# v0.6.0 — Portfolio & Reliability Update (release candidate)

Changes since v0.5.3:
- Replaced the monolithic CLI loop with explicit modules and a task-oriented interface.
- Added user-owned JSON configuration and installed-model discovery.
- Added baseline tests, compact fresh contexts and non-streaming native tool calls.
- Moved success reporting fully into deterministic verification; no extra finalization inference after a successful edit.
- Added source allowlists, tracked-file-only inspection, Git clean-baseline requirement, exact fresh-read validation and bounded repair rollback.
- Added five reproducible benchmark cases, automated tests and a CI workflow.

Trade-offs:
- The old interactive chat menu and slash commands are not carried forward; this release focuses on reproducible coding tasks. Keep the original v0.5.3 script separately if you still use them.
- A fresh compact context may reduce prior-turn format issues but cannot guarantee elimination of blank or malformed model responses. The controller bounds and records these failures.
- Current verification is C++17/g++ specific; new project adapters and test generation are roadmap work.
- A live Windows/Ollama acceptance run is needed before tagging a public release. The example project and deterministic orchestration are independently testable.
