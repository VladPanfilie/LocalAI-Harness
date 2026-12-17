"""User-owned configuration; no model-controlled commands or targets."""
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import json
import re
from urllib.parse import urlsplit


def relative_path(value):
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ValueError("Use a nonempty workspace-relative path with forward slashes.")
    p = PurePosixPath(value)
    if p.is_absolute() or any(x in ("..", ".git") for x in value.lower().split("/")):
        raise ValueError("Path outside workspace or Git metadata is forbidden.")
    return p.as_posix()


def positive(value, name, maximum):
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"{name} must be an integer in 1..{maximum}")
    return value


@dataclass(frozen=True)
class Target:
    name: str
    sources: tuple[str, ...]


@dataclass(frozen=True)
class Config:
    workspace: Path
    model: str
    editable: tuple[str, ...]
    targets: tuple[Target, ...]
    endpoint: str = "http://127.0.0.1:11434"
    compiler: str = "g++"
    max_steps: int = 18
    max_repairs: int = 2
    predict: int = 1000
    repair_predict: int = 1800
    context: int = 8192
    total_generation: int = 10000
    http_timeout: int = 180
    build_timeout: int = 30
    test_timeout: int = 10
    keep_alive: str = "30m"

    @classmethod
    def load(cls, filename):
        path = Path(filename).resolve()
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Config must be a JSON object")
        raw["workspace"] = (path.parent / raw["workspace"]).resolve()
        if not isinstance(raw.get("editable"), list) or not isinstance(raw.get("targets"), list):
            raise ValueError("editable and targets must be arrays")
        raw["editable"] = tuple(relative_path(v) for v in raw["editable"])
        if not raw["editable"] or len(set(raw["editable"])) != len(raw["editable"]):
            raise ValueError("Provide a nonempty unique source allowlist")
        targets = []
        for t in raw["targets"]:
            name = t["name"]
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
                raise ValueError("Invalid test target name")
            if not isinstance(t["sources"], list) or not t["sources"]:
                raise ValueError("A test target needs source files")
            targets.append(Target(name, tuple(relative_path(v) for v in t["sources"])))
        if not targets or len({t.name for t in targets}) != len(targets):
            raise ValueError("Provide at least one uniquely named test target")
        for t in targets:
            if not set(t.sources) - set(raw["editable"]):
                raise ValueError(f"{t.name}: at least one source must be protected from edits")
        raw["targets"] = tuple(targets)
        cfg = cls(**raw)
        for key, limit in {"max_steps":100, "predict":8192, "repair_predict":8192,
                           "context":131072, "total_generation":100000,
                           "http_timeout":3600, "build_timeout":600, "test_timeout":600}.items():
            positive(getattr(cfg, key), key, limit)
        if type(cfg.max_repairs) is not int or not 0 <= cfg.max_repairs <= 10:
            raise ValueError("max_repairs must be in 0..10")
        if cfg.context < 4096 or max(cfg.predict, cfg.repair_predict) >= cfg.context:
            raise ValueError("Context must be >=4096 and larger than generation per call")
        endpoint = urlsplit(cfg.endpoint)
        if endpoint.scheme != "http" or endpoint.hostname not in ("127.0.0.1", "localhost", "::1") or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment or endpoint.path not in ("", "/"):
            raise ValueError("Use a local HTTP Ollama endpoint")
        if not isinstance(cfg.compiler, str) or not cfg.compiler or not isinstance(cfg.model, str) or not cfg.model:
            raise ValueError("compiler and model must be nonempty strings")
        return cfg
