"""Reproduce the historical regressions in disposable clean Git repositories."""
from pathlib import Path
import json
import shutil
import subprocess

# Every mutation is exact and checked, using the user's known-good workspace.
CASES = {
    "reload": ("Weapon.cpp", "if (W.IsReloading || W.Ammo <= 0)",
               "if (W.Ammo <= 0)",
               "Fix the bug that allows the pistol to fire while it is reloading. Make the smallest necessary code change. Do not change unrelated behavior."),
    "stamina": ("Player.cpp", """        if (P.Stamina <= 0.0f) {
            P.Stamina = 0.0f;
            P.IsSprinting = false;
        }""", "        if (P.Stamina < 0.0f) P.Stamina = 0.0f;",
               "Fix the bug that allows the player to remain in the sprinting state after stamina is fully depleted. Make the smallest necessary code change. Do not change unrelated behavior."),
    "respawn": ("TrainingDummy.cpp", "if (D.RespawnRemaining <= 0.0f)", "if (D.RespawnRemaining < 0.0f)",
                "Fix the bug that prevents an inactive training dummy from respawning when its respawn timer expires. Make the smallest necessary code change. Do not change unrelated behavior."),
    "damage": ("TrainingDummy.cpp", "if (!D.Active || Damage <= 0)", "if (!D.Active)",
               "Fix the bug that allows zero or negative damage to change an active training dummy's state. Invalid damage must have no effect. Make the smallest necessary code change. Do not change unrelated behavior."),
    "integration": ("Weapon.cpp", "if (W.IsReloading || W.Ammo <= 0)", "if (W.IsReloading && W.Ammo <= 0)",
                    "A regression has been introduced into the combat/training-dummy interaction. Inspect the project, determine the cause, and fix it. Make the smallest appropriate change. Use available build/test tools to verify the result."),
}


def create(case, destination, model="gemma4:e4b"):
    dest = Path(destination).resolve()
    if dest.exists():
        raise ValueError("Choose a new, nonexistent demo directory")
    fixture = Path(__file__).resolve().parent.parent / "examples" / "combat"
    if not fixture.is_dir():
        raise ValueError("The example fixture is missing; run from the extracted source release")
    dest.mkdir(parents=True)
    root = dest / "workspace"
    shutil.copytree(fixture, root)
    if case != "clean":
        filename, correct, buggy, _ = CASES[case]
        path = root / filename
        body = path.read_text(encoding="utf-8")
        if body.count(correct) != 1:
            raise ValueError("Fixture drift: expected exactly one mutation site")
        path.write_text(body.replace(correct, buggy, 1), encoding="utf-8")
    def git(*args):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, timeout=20)
    git("init")
    git("add", ".")
    git("-c", "user.name=LocalAI fixture", "-c", "user.email=fixture@example.invalid",
        "-c", "commit.gpgsign=false", "commit", "-m", f"Benchmark baseline: {case}")
    config = {
        "workspace": "workspace", "model": model, "compiler": "g++",
        "editable": ["Weapon.cpp", "Weapon.h", "Player.cpp", "Player.h",
                     "TrainingDummy.cpp", "TrainingDummy.h", "CombatSystem.cpp", "CombatSystem.h"],
        "targets": [
            {"name":"WeaponTests","sources":["Weapon.cpp","WeaponTests.cpp"]},
            {"name":"PlayerTests","sources":["Player.cpp","PlayerTests.cpp"]},
            {"name":"TrainingDummyTests","sources":["TrainingDummy.cpp","TrainingDummyTests.cpp"]},
            {"name":"CombatSystemTests","sources":["Weapon.cpp","TrainingDummy.cpp","CombatSystem.cpp","CombatSystemTests.cpp"]},
        ]
    }
    config_path = dest / "config.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    prompt = CASES[case][3] if case != "clean" else "Inspect this project and explain how combat is implemented."
    (dest / "task.txt").write_text(prompt + "\n", encoding="utf-8")
    return config_path, prompt
