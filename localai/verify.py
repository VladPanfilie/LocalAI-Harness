"""Deterministic verification; fixed targets, fresh binaries and real exit codes."""
from dataclasses import dataclass, asdict
from pathlib import Path
import subprocess
import tempfile
import time
from .workspace import clip


@dataclass
class Result:
    target: str
    stage: str
    passed: bool
    exit_code: int | None
    output: str
    seconds: float


def execute(target, stage, argv, cwd, timeout):
    start = time.monotonic()
    # Spool output to disk instead of accumulating unbounded stdout in memory.
    with tempfile.TemporaryFile() as output:
        try:
            process = subprocess.run(argv, cwd=cwd, stdout=output, stderr=subprocess.STDOUT, timeout=timeout)
            code = process.returncode
            extra = ""
        except subprocess.TimeoutExpired:
            code, extra = None, f"\nTimeout after {timeout}s"
        except OSError as exc:
            code, extra = None, f"\n{exc}"
        size = output.tell()
        output.seek(max(0, size - 4000))
        message = ("[earlier output omitted]\n" if size > 4000 else "") + output.read(4000).decode("utf-8", errors="replace") + extra
    return Result(target, stage, code == 0, code, message, round(time.monotonic() - start, 3))


def verify(config, workspace, require_audit=True, log=lambda message: None):
    audit_ok, diff = workspace.audit() if require_audit else (True, "Not requested (standalone/baseline test run)")
    results = []
    with tempfile.TemporaryDirectory(prefix="localai-build-") as folder:
        for target in config.targets:
            exe = Path(folder) / (target.name + ".exe")
            argv = [config.compiler, "-std=c++17", *[str(workspace.path(f)) for f in target.sources], "-o", str(exe)]
            build = execute(target.name, "build", argv, folder, config.build_timeout)
            if build.passed and not exe.is_file():
                build.passed = False
                build.output += "\nCompiler did not produce an executable"
            results.append(build)
            log(f"{target.name}: build {'PASS' if build.passed else 'FAIL'}")
            test = execute(target.name, "test", [str(exe)], folder, config.test_timeout) if build.passed else Result(target.name, "test", False, None, "Skipped: build failed", 0)
            results.append(test)
            log(f"{target.name}: test {'PASS' if test.passed else 'FAIL'}")
    if require_audit:
        audit_ok, diff = workspace.audit()  # check again after trusted tests run
    return {"passed": audit_ok and bool(results) and all(r.passed for r in results),
            "audit_required": require_audit, "audit_passed": audit_ok if require_audit else None, "diff": diff, "results": [asdict(r) for r in results]}


def packet(verification):
    lines = ["Verification: " + ("PASS" if verification["passed"] else "FAIL"),
             "Git audit: " + ("PASS" if verification["audit_passed"] else "FAIL") if verification["audit_required"] else "Git audit: not required (baseline/standalone)"]
    for r in verification["results"]:
        lines.append(f"{r['target']} {r['stage']}: {'PASS' if r['passed'] else 'FAIL'} (exit={r['exit_code']})")
        if r["output"] and not r["passed"]:
            lines.append(clip(r["output"], 800))
    if verification["audit_required"] and not verification["audit_passed"]:
        lines.append(verification["diff"])
    return clip("\n".join(lines), 3500)
