"""Command-line interface: python -m localai --help."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys
import subprocess
from . import __version__
from .agent import run
from .config import Config
from .demo import CASES, create
from .ollama import Ollama
from .verify import verify, packet
from .workspace import Workspace


def save_report(path, record, workspace):
    if path:
        target = Path(path).resolve()
        if target.is_relative_to(workspace.resolve()):
            raise ValueError("Report must be saved outside the repository")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2)
            stream.write("\n")
        print(f"Report: {target}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="LocalAI verification-driven coding harness")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("run","verify","models"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--config", required=True)
        if name != "models":
            cmd.add_argument("--report")
        if name == "run":
            cmd.add_argument("--mode", required=True, choices=["inspect","edit"])
            cmd.add_argument("--model")
            group = cmd.add_mutually_exclusive_group(required=True)
            group.add_argument("--task-file")
            group.add_argument("task", nargs="?")
    for name in ("demo","benchmark"):
        cmd = sub.add_parser(name)
        cmd.add_argument("case", choices=list(CASES) + (["clean"] if name == "demo" else []))
        cmd.add_argument("destination")
        cmd.add_argument("--model", default="gemma4:e4b")
    args = parser.parse_args(argv)
    try:
        if args.command in ("demo","benchmark"):
            config_path, prompt = create(args.case, args.destination, args.model)
            print(f"Created isolated Git benchmark: {config_path.parent}")
            print("Task: " + prompt)
            if args.command == "demo":
                return 0
            cfg = Config.load(config_path)
            mode, report_path = "edit", str(config_path.parent / "report.json")
        else:
            cfg = Config.load(args.config)
            if args.command == "models":
                print("\n".join(Ollama(cfg).models()))
                return 0
            report_path = args.report
            if args.command == "verify":
                verification = verify(cfg, Workspace(cfg), require_audit=False, log=print)
                print(packet(verification))
                save_report(report_path, verification, cfg.workspace)
                return 0 if verification["passed"] else 1
            if args.model:
                cfg = replace(cfg, model=args.model)
            mode = args.mode
            prompt = Path(args.task_file).read_text(encoding="utf-8").strip() if args.task_file else args.task
        if report_path:
            target = Path(report_path).resolve()
            if target.exists() or target.is_relative_to(cfg.workspace):
                raise ValueError("Report must be a new path outside the workspace")
        result = run(cfg, Ollama(cfg), prompt, mode == "edit")
        print("\nRESULT: " + result["status"].upper() + " — " + result["reason"])
        if result["status"] == "verified":
            print(result["verifications"][-1]["diff"])
            print("Verified changes remain uncommitted for human review.")
        elif result["status"] == "inspected":
            print(result["answer"])
        elif mode == "edit":
            print("Rollback: " + ("; ".join(result["rollback_errors"]) if result["rollback_errors"] else "clean baseline restored"))
        print(f"Model calls: {result['calls']} | patches: {result['patches']} | generated tokens: {result['generated_tokens']} | cumulative prompt tokens: {result['prompt_tokens']} | wall: {result['wall_seconds']}s")
        save_report(report_path, result, cfg.workspace)
        return 0 if result["status"] in ("verified","inspected") else 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"LocalAI: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
