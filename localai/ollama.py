"""Native Ollama chat API adapter. Fresh compact context; no streamed tool parsing."""
import json
import urllib.request


def tool(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required}}}


S = {"type": "string"}
I = {"type": "integer"}
READ_TOOLS = [
    tool("list", "List tracked paths, optionally below a directory.", {"path": S}, []),
    tool("find", "Search tracked text by literal substring.", {"text": S}, ["text"]),
    tool("read", "Read a tracked UTF-8 source file.", {"path": S}, ["path"]),
    tool("read_lines", "Read a 1-based range of lines.", {"path": S, "start_line": I, "end_line": I}, ["path", "start_line", "end_line"]),
]
PATCH_TOOL = tool("apply_patch", "Replace one unique exact recently read text span in an allowed source file.",
                  {"path": S, "old_text": S, "new_text": S}, ["path", "old_text", "new_text"])


class Ollama:
    def __init__(self, config):
        self.config = config

    def request(self, path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.config.endpoint.rstrip("/") + path, data=body,
                                     headers={"Content-Type": "application/json"})
        # Do not route a loopback request through environmental HTTP proxies.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=self.config.http_timeout) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Ollama response exceeded 2 MB")
        value = json.loads(raw)
        if not isinstance(value, dict) or value.get("error"):
            raise ValueError(f"Ollama error: {value}")
        return value

    def models(self):
        return [item["name"] for item in self.request("/api/tags").get("models", [])]

    def complete(self, system, state, limit, edit):
        result = self.request("/api/chat", {
            "model": self.config.model, "stream": False, "think": False,
            "keep_alive": self.config.keep_alive,
            "options": {"num_ctx": self.config.context, "num_predict": limit, "temperature": 0},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": state}],
            "tools": READ_TOOLS + ([PATCH_TOOL] if edit else []),
        })
        if result.get("done") is not True or not isinstance(result.get("message"), dict):
            raise ValueError("Incomplete or malformed Ollama response")
        return result
