# LocalAI

**A verification-driven coding agent for local open-weight language models.**

LocalAI is a Python orchestration harness for Ollama that gives a local model controlled repository inspection and scoped text editing, while keeping the authority to accept a change in deterministic software. The model proposes a change; the harness independently audits the Git diff, compiles the project, runs every configured regression suite, and either accepts the patch, requests a bounded repair, or restores its own edits.

Version 0.6.0 is a portfolio-oriented release candidate, derived from an experimental Windows harness developed through repeated C++ bug-fixing sessions. It is intended for small, existing Git repositories and focused fixes—not unrestricted autonomous development.

## What it demonstrates

- Native Ollama function calls for tracked-file discovery, literal search, inspection and exact text replacement.
- Explicit read-only inspection versus edit mode; source allowlists, fresh-read checks and path containment.
- Pre-edit build/test evidence and deterministic post-edit verification of all configured C++ suites.
- A bounded repair loop driven by actual compiler and test diagnostics, with independent step, per-call generation and task generation limits.
- Compact state snapshots instead of repeatedly sending the full conversation, configurable model/context parameters and structured telemetry.
- Rollback of harness-owned text edits on unsuccessful runs, with conflict detection and no automatic Git commits.
- Reproducible unit and cross-component bug scenarios, plus automated harness tests that do not require an LLM.

## How it works

```mermaid
flowchart TD
    A[Task + trusted configuration] --> B[Check clean Git baseline]
    B --> C[Build and run configured tests]
    C --> D[Local Ollama model + compact evidence]
    D --> E[Allowlisted read or exact patch]
    E -->|Read| D
    E -->|Patch| F[Git audit + all builds and tests]
    F -->|Pass| G[Verified diff for human review]
    F -->|Fail, budget remains| D
    F -->|Fail, budget exhausted| H[Rollback harness edits]
    D -->|No progress / budget exhausted| H
```

Inspection mode is separate: it exposes only read tools and returns the model's explanation without claiming test verification.

## Quick start

Requirements:

- Python 3.10 or later (standard library only).
- Git and a C++17-compatible `g++` available on PATH.
- [Ollama](https://ollama.com/) running locally with a tool-capable model installed.

From the extracted source directory, use PowerShell, CMD or a Linux shell:

```console
python -m localai --help
python -m localai demo integration runs/integration
python -m localai models --config runs/integration/config.json
```

The demo command creates a **new, isolated Git repository** with an intentionally incorrect implementation and committed, protected regression tests. It never edits your original repository. If the default model (`gemma4:e4b`) is not installed, select an installed model with `--model` on the run command, or pull a compatible model using Ollama.

Confirm the baseline regression (the following command is expected to return a nonzero status):

```console
python -m localai verify --config runs/integration/config.json
```

Run the agent:

```console
python -m localai run --config runs/integration/config.json --mode edit --task-file runs/integration/task.txt --report runs/integration/report.json
```

Or run a fresh benchmark in one command:

```console
python -m localai benchmark integration runs/integration-02 --model gemma4:e4b
```

After a successful result, review the actual change, rather than committing blindly:

```console
git -C runs/integration/workspace status --short
git -C runs/integration/workspace diff
python -m localai verify --config runs/integration/config.json
```

A successful agent run leaves the verified diff **uncommitted**. An unsuccessful run attempts to restore harness-owned edits. It refuses to overwrite detected external edits and reports any rollback conflict. Reports are written outside the target repository. Choose a different report path for each run.

### Inspect without modifying code

```console
python -m localai run --config runs/integration/config.json --mode inspect "Explain how the combat system handles a failed attack."
```

### Use your own workspace

Copy `config.example.json` to `config.local.json`. Set `workspace` to the root of an existing Git repository; relative paths resolve from the **configuration file's directory**, not the terminal's current directory. On Windows JSON, paths such as `C:/LocalAI/workspace` are convenient. Pick a tool-capable local model, explicitly list the source files it may edit, and configure the regression targets. Do not put test files or verification configuration in the edit allowlist.

Commit your intended baseline or stash unrelated work before an edit run. New files, deletes, renames, staged changes and arbitrary shell commands are not agent operations in this release. The configured compiler and tests are trusted local programs.

The default budget is 18 model calls, 1,000 generation tokens per normal call, 1,800 per repair call, 10,000 total requested/observed generation tokens (when the API reports counts), at most three successful patches (initial + two repairs), and an 8,192-token model context. See [configuration and boundaries](docs/architecture.md) for details. The cumulative prompt count can exceed the context setting because it sums multiple calls; context is per invocation.

### Benchmark matrix

The included fixture reproduces the project's historical regressions while keeping all four current suites available. The prompts describe symptoms, not the solution.

| Case | Regression | Main expected failing suite(s) |
|---|---|---|
| `reload` | Firing allowed during reload | WeaponTests, CombatSystemTests |
| `stamina` | Sprinting continues after depletion | PlayerTests |
| `respawn` | Timer reaching exactly zero misses respawn | TrainingDummyTests |
| `damage` | Invalid damage modifies dummy health | TrainingDummyTests |
| `integration` | Invalid attacks propagate through combat subsystem | WeaponTests, CombatSystemTests |

Use a fresh destination per case/model/repetition. See [benchmark protocol](docs/benchmarks.md) for repeatable measurements and the distinction between historical model runs and current automated tests.

### Initial Live Model Benchmarks

Hardware: NVIDIA Tesla T4 16 GB, Intel Xeon E5-2637 v4, 32 GB RAM, Windows 10.

| Model | Benchmark | Result | Wall Time |
|---|---|---|---:|
| Gemma 4 12B | Combat integration | Verified — 4/4 regression suites passed | 41.69s |
| Gemma 4 E4B | Combat integration | Safe termination | 19.95s |
| Gemma 4 E4B | Dummy respawn | Safe termination | 35.06s |

These preliminary trials demonstrate successful local model integration, deterministic verification, bounded execution and safe handling of unsuccessful model responses. Broader model benchmarking is ongoing.

## Test the harness

```console
python -m unittest discover -s tests -v
```

The suite uses real Git repositories and C++ compiler/executables, scripted model outputs, and a loopback HTTP test for the Ollama request format. Cases include successful repair following compiler errors and regression-test failures, failed-patch rollback, read-only enforcement, edit allowlists, dirty Git rejection, stale-read protection, external-edit conflict detection, timeouts and action budgets. No model download or live Ollama server is required for these automated tests. The included [test results](docs/test-results.txt) and [example verification report](docs/example-verification.json) capture a real Git/compiler/test run with scripted model outputs.

## Current boundaries

- This is a **single-model worker and deterministic controller**, not a multi-agent planner or a general-purpose terminal agent.
- Passing configured tests is evidence for tested behavior, not proof that the whole program is correct. Tests are user-selected; automatic test generation and selection are future work.
- The bundled verifier targets small C++17 projects. Unreal Engine/UBT integration, arbitrary build recipes, file creation, and large-repository retrieval are not implemented.
- Model compatibility, timing and reliability vary. The non-streaming native tool API and compact state format still need live Ollama benchmarking on the target workstation.
- This is not a security sandbox. Only use trusted repositories, compilers and tests; generated C++ is executed locally with your user's permissions. Do not run concurrently with other editors or agents. Ignored files and arbitrary test side effects are not comprehensively tracked or rolled back. A forced process termination or power loss can leave changes on disk.

## Repository layout

```text
localai/             Controller, Ollama adapter, workspace safety, verification, CLI
examples/combat/     Known-good historical C++ fixture and four test suites
tests/               Deterministic harness and scenario tests
docs/                Architecture, benchmarks and release notes
config.example.json   Example user-owned target configuration
.github/workflows/   Automated Linux test workflow
```

## Roadmap

1. Benchmark v0.6 against multiple local tool-capable models and context sizes on the T4.
2. Add a human-approved test-plan proposal layer and richer test adapters.
3. Add repository indexing and task decomposition for larger codebases.
4. Experiment with planner/worker routing and separate verification/repair contracts.
5. Explore safe integration with Unreal Engine build and automation tools.

## License

License selection is pending the repository owner's review. No redistribution license is asserted by this release candidate.
