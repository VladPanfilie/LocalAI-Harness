# Architecture and reliability contract

## Separation of responsibility

| Component | Responsibility |
|---|---|
| `config.py` | Owner-selected workspace, model, source allowlist, test targets and limits |
| `ollama.py` | Native non-streaming HTTP chat requests to local Ollama; typed tool schemas |
| `workspace.py` | Tracked paths, UTF-8 reads, exact unique replacement, audit and rollback |
| `verify.py` | Fresh temporary binaries, real compiler/process exit codes, per-stage timeouts |
| `agent.py` | Bounded task loop; authoritative verification gate; diagnostics and telemetry |
| `demo.py` | Reproducible deliberate regressions in isolated Git repositories |
| `__main__.py` | Explicit modes, reports, model inventory and command-line entry point |

The controller starts every edit task from a clean committed repository and obtains baseline test results. A failing baseline is intentional for bug benchmarks. The model receives the task, limited recent evidence and latest failure packet on each invocation. The original reasoning transcript is not carried over. The action contract rejects multiple calls in one response; exactly one successful source replacement triggers complete verification.

A patch is accepted only when the final Git audit finds precisely the harness-owned modified tracked paths, no staged or untracked nonignored changes, no unexpected HEAD change, a nonempty diff and no whitespace errors, and all targets have successfully compiled and run. The audit is repeated after tests. The owner reviews and commits the result separately. Three consecutive empty, invalid or repeated actions stop the run, in addition to the step and generation budgets. An edit task cannot be completed merely by a model-generated answer.

## Configuration

- `workspace`: Git root; relative to the JSON file.
- `model`: installed Ollama tag, overridable via `run --model`.
- `editable`: exact tracked source paths, forward slashes; keep tests and config outside this list.
- `targets`: nonempty unique names and lists of tracked C++ source files. Each target must include at least one noneditable source; the owner must ensure these are actual test programs.
- `compiler`: trusted g++ executable (PATH or absolute path).
- `endpoint`: loopback HTTP address only; defaults to http://127.0.0.1:11434.
- `max_steps`: maximum model invocations; 18 default.
- `max_repairs`: additional successful patches permitted; two default.
- `predict`, `repair_predict`: per-call requested output caps, 1,000 / 1,800 by default.
- `total_generation`: task generation budget, default 10,000. Reported eval counts count against it; where omitted, the requested cap is charged conservatively. This is not a server-side cancellation mechanism.
- `context`: requested Ollama context; 8,192 default. Evidence truncation is character-based and approximate, not exact token accounting. Larger contexts consume more KV cache memory.
- `http_timeout`, `build_timeout`, `test_timeout`: seconds, defaults 180 / 30 / 10. HTTP timeout is a socket timeout; process timeout applies to the directly launched child, not a process-tree sandbox.
- `keep_alive`: model residency, default 30 minutes. Inference requests set thinking off and temperature zero where supported.

## Rollback and trust

Only source bytes recorded before a harness patch are restored; on an external edit conflict, the harness refuses to overwrite newer bytes. It does not use destructive `git reset --hard`, modify the index, or automatically commit. Normal exceptions and Ctrl+C enter rollback; a hard kill, disk failure or concurrent mutation can defeat this mechanism. The user should inspect Git status and diff after any conflict. Keep the workspace isolated and backed up.

Path checks and read-only mode limit the model's tool surface; they do not isolate compiler/test execution. A trusted test executable can perform arbitrary local operations. Git filters, hooks, ignored files, subprocess descendants, junctions and filesystem races are not a hardened security boundary. The tool is for trusted local coding projects. Model-proposed code should be reviewed before use in a sensitive environment.

## Telemetry

JSON reports capture baseline verification, every patch verification, actual exit codes, bounded stdout/stderr, Git diff, per-step tool or no-action events, cumulative prompt/generated counts, charged generation budget, inference/prompt/generation/load timings when supplied, wall time and rollback conflicts. Missing API durations are recorded as zero; rate is null when no generation duration is available. These are observations per run, not claims about general model accuracy.
