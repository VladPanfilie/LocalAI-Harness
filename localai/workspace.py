"""Repository access and bounded, reversible text editing."""
import hashlib
import os
from pathlib import Path
import stat
import subprocess
import tempfile
from .config import relative_path


TEXT_SUFFIXES = {".cpp", ".h", ".hpp", ".c", ".cc", ".py", ".txt", ".md", ".json", ".ini", ".cmake", ".cs", ".js", ".ts"}
MAX_BYTES = 256_000
MAX_OUTPUT = 8000


def clip(text, limit=MAX_OUTPUT):
    return text if len(text) <= limit else text[:limit] + "\n[output truncated]"


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=20, check=False)
    if result.returncode:
        raise ValueError("Git: " + (result.stderr + result.stdout).decode("utf-8", errors="replace").strip())
    return result.stdout


def atomic_write(path, data):
    mode = stat.S_IMODE(path.stat().st_mode)
    fd, name = tempfile.mkstemp(prefix=".localai-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


class Workspace:
    def __init__(self, config, edit=False):
        self.root = config.workspace.resolve()
        self.edit = edit
        self.editable = set(config.editable)
        if Path(git(self.root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != self.root:
            raise ValueError("Workspace must be the root of a Git repository")
        self.head = git(self.root, "rev-parse", "HEAD")
        self.tracked = set(git(self.root, "ls-files", "-z").decode().rstrip("\0").split("\0"))
        self.inspected = {}
        self.original = {}
        self.written = {}
        if edit:
            if self.status():
                raise ValueError("Edit requires a clean Git working tree (including untracked files). Commit or stash your changes first.")
            for name in self.editable:
                self.path(name)
        for target in config.targets:
            for name in target.sources:
                self.path(name)

    def status(self):
        return git(self.root, "status", "--porcelain=v1", "-z", "--untracked-files=all")

    def path(self, name):
        name = relative_path(name)
        if name not in self.tracked:
            raise ValueError("Only tracked files can be accessed: " + name)
        path = self.root / name
        for part in [path, *path.parents]:
            if part == self.root:
                break
            if part.is_symlink():
                raise ValueError("Symlink access is forbidden")
        if not path.is_file() or not path.resolve().is_relative_to(self.root):
            raise ValueError("Not a regular workspace file")
        return path

    def data(self, name):
        path = self.path(name)
        if path.suffix.lower() not in TEXT_SUFFIXES or path.stat().st_size > MAX_BYTES:
            raise ValueError("Unsupported text type or file exceeds 256 KB")
        return path.read_bytes()

    @staticmethod
    def normalized(data):
        return data.decode("utf-8").replace("\r\n", "\n")

    def list(self, path="."):
        prefix = relative_path(path)
        entries = sorted(p for p in self.tracked if prefix == "." or p.startswith(prefix + "/") or p == prefix)
        return clip("\n".join(entries) or "No tracked paths found")

    def read(self, path, start_line=None, end_line=None):
        name = relative_path(path)
        data = self.data(name)
        text = self.normalized(data)
        if start_line is None:
            excerpt = text[:MAX_OUTPUT]
            result = clip(text)
        else:
            if type(start_line) is not int or type(end_line) is not int or not 1 <= start_line <= end_line or end_line - start_line >= 400:
                raise ValueError("Use valid 1-based ranges of at most 400 lines")
            lines = text.splitlines(keepends=True)
            if start_line > len(lines):
                raise ValueError("Requested line is beyond end of file")
            excerpt = "".join(lines[start_line-1:end_line])[:MAX_OUTPUT]
            result = clip(excerpt.rstrip("\n"))
            result = f"Lines {start_line}..{min(end_line,len(lines))}:\n" + result
        # Preserve only bytes actually shown; a new read replaces previous evidence.
        self.inspected[name] = (hashlib.sha256(data).digest(), excerpt)
        return result

    def find(self, text):
        if not isinstance(text, str) or not text or len(text) > 512:
            raise ValueError("Search must be 1..512 characters")
        results = []
        for name in sorted(self.tracked):
            try:
                body = self.normalized(self.data(name))
            except (OSError, ValueError):
                continue
            for i, line in enumerate(body.splitlines(), 1):
                if text.casefold() in line.casefold():
                    results.append(f"{name}:{i}: {line[:400]}")
                    if len(results) >= 100:
                        return clip("\n".join(results) + "\n[match limit reached]")
        return clip("\n".join(results) or "No matches")

    def patch(self, path, old_text, new_text):
        if not self.edit:
            raise ValueError("Read-only mode: edits disabled")
        name = relative_path(path)
        if name not in self.editable:
            raise ValueError("File is not in the source edit allowlist")
        if not isinstance(old_text, str) or not isinstance(new_text, str) or not old_text or old_text == new_text or max(len(old_text), len(new_text)) > 12000 or "\r" in old_text or "\r" in new_text:
            raise ValueError("Use distinct exact text, nonempty old_text, LF line endings, <=12000 chars")
        data = self.data(name)
        observed = self.inspected.get(name)
        if not observed or observed[0] != hashlib.sha256(data).digest() or old_text not in observed[1]:
            raise ValueError("Read the current file and the exact text before editing")
        if name in self.written and data != self.written[name]:
            raise ValueError("File changed outside this task")
        current = self.normalized(data)
        if current.count(old_text) != 1:
            raise ValueError("Exact old_text must occur once")
        # Reject mixed line endings rather than silently rewriting them.
        if b"\r" in data.replace(b"\r\n", b"") or (b"\r\n" in data and b"\n" in data.replace(b"\r\n", b"")):
            raise ValueError("Mixed or unsupported line endings")
        updated = current.replace(old_text, new_text, 1)
        if b"\r\n" in data:
            updated = updated.replace("\n", "\r\n")
        encoded = updated.encode("utf-8")
        if len(encoded) > MAX_BYTES:
            raise ValueError("Patched file exceeds size limit")
        self.original.setdefault(name, data)
        self.written[name] = encoded
        atomic_write(self.path(name), encoded)
        self.inspected.pop(name, None)
        return f"PATCH APPLIED: {name}"

    def audit(self):
        try:
            if git(self.root, "rev-parse", "HEAD") != self.head:
                raise ValueError("HEAD changed during task")
            records = [r for r in self.status().split(b"\0") if r]
            changed = set()
            for record in records:
                if not record.startswith(b" M "):
                    raise ValueError("Unexpected staged/untracked/deleted/renamed file: " + repr(record))
                changed.add(record[3:].decode("utf-8"))
            expected = {name for name, data in self.written.items() if data != self.original[name]}
            if not expected or changed != expected or not changed <= self.editable:
                raise ValueError(f"Unexpected changed-file set: {sorted(changed)}; expected {sorted(expected)}")
            for name in changed:
                if self.data(name) != self.written[name]:
                    raise ValueError("Unexpected file contents: " + name)
            git(self.root, "diff", "--check")
            diff = git(self.root, "diff", "--no-ext-diff", "--no-textconv", "--").decode("utf-8", errors="replace")
            return True, clip(diff)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            return False, str(exc)

    def rollback(self):
        errors = []
        for name, original in self.original.items():
            try:
                current = self.data(name)
                if current == original:
                    continue
                if current != self.written.get(name):
                    raise ValueError("External edit detected; refusing to overwrite")
                atomic_write(self.path(name), original)
            except (OSError, ValueError) as exc:
                errors.append(f"{name}: {exc}")
        try:
            if git(self.root, "rev-parse", "HEAD") != self.head or self.status():
                errors.append("Repository is not back to its clean starting state; inspect git status.")
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            errors.append(str(exc))
        return errors
