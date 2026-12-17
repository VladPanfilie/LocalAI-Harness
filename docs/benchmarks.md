# Benchmark protocol

The sample workspace comes from the user's own C++ fixture at commit `0db1198` (combat integration tests). The supplied ZIP matched the Git bundle after line-ending normalization. The source fixture is the known-good version, not a separate reproduction of the original tests. Each demo creates a clean repository and injects a single exact mutation. The original Git bundle and author metadata are not included.

## Running a fair comparison

1. Record model tag, quantization (from Ollama's model metadata), Ollama version, GPU(s), available VRAM, context, generation limits, and hardware.
2. Run `python -m localai benchmark CASE runs/CASE-MODEL-01 --model MODEL`.
3. Repeat in a fresh directory for each attempt. Never reuse an already-fixed fixture.
4. Compare verified success/failure, initial versus final failing tests, patch/repair count, tool/model calls, empty results, cumulative prompt/generated tokens, wall time, and changed files.
5. Inspect successful diffs for unnecessary behavior changes even when tests pass.
6. Report cold versus warm model loads separately; the 30-minute keep-alive can affect timing. Monitor the T4's temperature and VRAM during live runs.

Use `reload`, `stamina`, `respawn`, `damage` and `integration`. Treat multiple repetitions as separate trials. The test suite checks the deterministic fixture repair path independently of model inference.

## Historical observations (not v0.6 benchmarks)

Earlier development sessions on the Quadro M4000 with Gemma 4 E4B illustrate why the controller evolved:

| Task | Observed result | Model calls | Wall time |
|---|---|---:|---:|
| Reload guard | Verified build and regression test in an earlier harness | 15 | 288.02 s |
| Sprint depletion including exact zero | Two configured suites passed | 7 | 228.90 s |
| Dummy exact-zero respawn | Three suites passed | 6 | 253.81 s |
| Invalid dummy damage | Three suites passed | 6 | 132.19 s |
| Combat integration regression | Initial attempt stopped without a patch | 8 | 217.31 s |

These are individual historical terminal observations, not controlled repeated trials. Different harness settings and suite counts prevent a fair direct speed comparison. The new version has not yet been benchmarked with live Gemma, Qwen, or the Tesla T4. Scripted responses in automated tests validate orchestration rather than model intelligence.
