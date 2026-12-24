"""Minimal client for `figcraft-cli mcp` (newline-delimited JSON-RPC over stdio). Standard library only.

    with FigcraftMcp() as fc:                 # headless engine session
        doc = fc.call("open_file", {"path": "/abs/x.figcraft"})
        tree = fc.call("get_node", {"id": 2, "depth": 1000})
    FigcraftMcp(attach=7979)                  # drive the running FigCraft app instead
"""
import json
import os
import subprocess

CLI = os.environ.get("FIGCRAFT_CLI", os.path.expanduser("~/.local/bin/figcraft-cli"))


class FigcraftError(Exception):
    pass


class FigcraftMcp:
    def __init__(self, attach=None, cli=CLI, timeout=120):
        args = [cli, "mcp"] + (["--attach", str(attach)] if attach else [])
        self.proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     text=True, bufsize=1)
        self.next_id = 0
        self.timeout = timeout
        self._request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                     "clientInfo": {"name": "psd-to-figcraft", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, msg):
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def _request(self, method, params):
        self.next_id += 1
        rid = self.next_id
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise FigcraftError(f"figcraft-cli mcp closed: {self.proc.stderr.read()[-400:]}")
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if msg.get("id") != rid:
                continue
            if "error" in msg:
                raise FigcraftError(f"{method}: {msg['error']}")
            return msg.get("result", {})

    def call(self, tool, args=None):
        result = self._request("tools/call", {"name": tool, "arguments": args or {}})
        text = "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        if result.get("isError"):
            raise FigcraftError(f"{tool}: {text}")
        try:
            return json.loads(text)
        except ValueError:
            return text

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
