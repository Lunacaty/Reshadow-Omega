#!/usr/bin/env python3
"""Lightweight authenticated Streamable HTTP MCP server for Vast.ai Reshadow V5.2."""
import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEFAULT_CWD = "/workspace/reshadow_v5"
WORK_DIR = Path("/workspace/reshadow_v5/runs/league_v5p1_d192")
MAX_OUT_BYTES = 48000

TOOLS = [
    {
        "name": "training_status",
        "description": "Get a fast snapshot of Reshadow V5.2 cloud training: watchdog_status.json, GPU utilization/VRAM, active processes, latest 5 generations from league_progress.jsonl, and tail of league.log.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "log_lines": {"type": "integer", "description": "Number of tail lines from league.log (default 20, max 100).", "default": 20}
            },
        },
    },
    {
        "name": "shell_exec",
        "description": "Execute a bash command on the Vast.ai cloud instance (default cwd /workspace/reshadow_v5).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Bash command to execute."},
                "cwd": {"type": "string", "description": "Working directory (default /workspace/reshadow_v5)."},
                "timeout_sec": {"type": "integer", "description": "Timeout in seconds (default 60, max 180).", "default": 60},
            },
            "required": ["command"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a text file on the Vast.ai cloud instance with optional line range or tail_lines.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or workspace-relative file path."},
                "start_line": {"type": "integer", "description": "1-based inclusive start line."},
                "end_line": {"type": "integer", "description": "1-based inclusive end line."},
                "tail_lines": {"type": "integer", "description": "Read last N lines of the file."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write or exact-replace text in a file on the Vast.ai cloud instance (creates a .bak backup before overwriting).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or workspace-relative file path."},
                "content": {"type": "string", "description": "Full content to write (omit if using old_str/new_str)."},
                "old_str": {"type": "string", "description": "Exact substring to replace."},
                "new_str": {"type": "string", "description": "Replacement substring."},
            },
            "required": ["path"],
        },
    },
]


def clip_text(s: str, limit: int = MAX_OUT_BYTES) -> str:
    b = s.encode("utf-8", errors="replace")
    if len(b) <= limit:
        return s
    head = b[: limit // 4].decode("utf-8", errors="replace")
    tail = b[-(limit * 3 // 4) :].decode("utf-8", errors="replace")
    return f"{head}\n... [truncated {len(b) - limit} bytes] ...\n{tail}"


def run_shell(cmd: str, cwd: str = DEFAULT_CWD, timeout_sec: int = 60) -> str:
    timeout_sec = max(1, min(180, int(timeout_sec or 60)))
    cwd = cwd or DEFAULT_CWD
    t0 = time.time()
    try:
        p = subprocess.run(
            ["bash", "-lc", cmd],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        dt = round(time.time() - t0, 2)
        out = {
            "exit_code": p.returncode,
            "duration_sec": dt,
            "stdout": clip_text(p.stdout),
            "stderr": clip_text(p.stderr),
        }
    except subprocess.TimeoutExpired as e:
        out = {
            "exit_code": -1,
            "timed_out": True,
            "duration_sec": round(time.time() - t0, 2),
            "stdout": clip_text((e.stdout or b"").decode("utf-8", errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")),
            "stderr": clip_text((e.stderr or b"").decode("utf-8", errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or "")),
        }
    return json.dumps(out, ensure_ascii=False, indent=2)


def tool_training_status(log_lines: int = 20) -> str:
    n = max(1, min(100, int(log_lines or 20)))
    res = {}
    ws = WORK_DIR / "watchdog_status.json"
    if ws.is_file():
        try:
            res["watchdog_status"] = json.loads(ws.read_text(encoding="utf-8"))
        except Exception as e:
            res["watchdog_status_error"] = str(e)
    prog = WORK_DIR / "league_progress.jsonl"
    if prog.is_file():
        lines = [l.strip() for l in prog.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        parsed = []
        for l in lines[-5:]:
            try:
                parsed.append(json.loads(l))
            except Exception:
                parsed.append(l)
        res["recent_generations"] = parsed
    llog = WORK_DIR / "league.log"
    if llog.is_file():
        lines = llog.read_text(encoding="utf-8", errors="replace").splitlines()
        res["league_log_tail"] = "\n".join(lines[-n:])
    try:
        gpu = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,utilization.gpu,utilization.memory,memory.used,memory.total", "--format=csv,noheader"],
            text=True, timeout=5,
        ).strip()
        res["gpu"] = gpu
    except Exception as e:
        res["gpu_error"] = str(e)
    try:
        ps = subprocess.check_output(
            ["bash", "-lc", "ps -eo pid,nlwp,pcpu,pmem,comm,args --sort=-pcpu | grep -E 'DeckSearch|run_v5_league|train_omega|omega_core|v5_overnight_watchdog|v5_monitor_server|watch_v5_acceptance' | grep -v grep"],
            text=True, timeout=5,
        ).strip()
        res["processes"] = ps
    except Exception:
        res["processes"] = ""
    return json.dumps(res, ensure_ascii=False, indent=2)


def resolve_path(p: str) -> Path:
    path = Path(p)
    if not path.is_absolute():
        path = Path(DEFAULT_CWD) / path
    return path


def tool_read_file(args: dict) -> str:
    path = resolve_path(args["path"])
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    tail_lines = args.get("tail_lines")
    if tail_lines:
        n = max(1, min(2000, int(tail_lines)))
        selected = lines[-n:]
        start = max(1, len(lines) - len(selected) + 1)
    else:
        start = max(1, int(args.get("start_line") or 1))
        end = int(args.get("end_line") or min(len(lines), start + 399))
        selected = lines[start - 1 : end]
    body = "\n".join(f"{start + i}: {l}" for i, l in enumerate(selected))
    return clip_text(body)


def tool_write_file(args: dict) -> str:
    path = resolve_path(args["path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        bak = path.with_suffix(path.suffix + ".bak_mcp")
        if not bak.exists():
            shutil.copy2(path, bak)
    if "old_str" in args and args["old_str"] is not None:
        text = path.read_text(encoding="utf-8")
        old_s = args["old_str"]
        new_s = args.get("new_str", "")
        count = text.count(old_s)
        if count != 1:
            raise ValueError(f"old_str matched {count} times (expected exactly 1)")
        path.write_text(text.replace(old_s, new_s, 1), encoding="utf-8")
        return f"Replaced 1 occurrence in {path}"
    elif "content" in args and args["content"] is not None:
        path.write_text(args["content"], encoding="utf-8")
        return f"Wrote {len(args['content'])} chars to {path}"
    else:
        raise ValueError("Provide either 'content' or 'old_str'+'new_str'")


def dispatch_tool(name: str, arguments: dict) -> str:
    arguments = arguments or {}
    if name == "training_status":
        return tool_training_status(arguments.get("log_lines", 20))
    if name == "shell_exec":
        return run_shell(arguments["command"], arguments.get("cwd", DEFAULT_CWD), arguments.get("timeout_sec", 60))
    if name == "read_file":
        return tool_read_file(arguments)
    if name == "write_file":
        return tool_write_file(arguments)
    raise ValueError(f"Unknown tool: {name}")


def make_handler(auth_token: str):
    session_id = secrets.token_hex(16)

    class McpHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            sys.stderr.write(f"[mcp] {self.address_string()} - {fmt % args}\n")

        def _send_json(self, code: int, payload, extra_headers=None):
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b""
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            if raw:
                self.wfile.write(raw)

        def _check_auth(self) -> bool:
            auth = self.headers.get("Authorization", "")
            if auth == f"Bearer {auth_token}":
                return True
            parsed = urllib.parse.urlsplit(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("token", [""])[0] == auth_token:
                return True
            parts = [p for p in parsed.path.split("/") if p]
            if parts and parts[0] == auth_token:
                return True
            return False

        def do_OPTIONS(self):
            self._send_json(204, None)

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/health":
                self._send_json(200, {"ok": True, "server": "reshadow-vast-mcp"})
                return
            if not self._check_auth():
                self._send_json(401, {"error": "Unauthorized"})
                return
            self._send_json(405, {"error": "Method Not Allowed (use POST for Streamable HTTP MCP)"})

        def do_DELETE(self):
            if not self._check_auth():
                self._send_json(401, {"error": "Unauthorized"})
                return
            self._send_json(200, {"ok": True})

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0") or "0")
            body = self.rfile.read(length) if length > 0 else b""
            if not self._check_auth():
                self._send_json(401, {"error": "Unauthorized"})
                return
            try:
                msg = json.loads(body.decode("utf-8"))
            except Exception as e:
                self._send_json(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {e}"}})
                return

            if isinstance(msg, list):
                responses = [r for r in (self._handle_rpc(m) for m in msg) if r is not None]
                if not responses:
                    self._send_json(202, None)
                else:
                    self._send_json(200, responses, {"Mcp-Session-Id": session_id})
                return

            resp = self._handle_rpc(msg)
            if resp is None:
                self._send_json(202, None, {"Mcp-Session-Id": session_id})
            else:
                self._send_json(200, resp, {"Mcp-Session-Id": session_id})

        def _handle_rpc(self, req: dict):
            req_id = req.get("id")
            method = req.get("method", "")
            params = req.get("params") or {}

            if method.startswith("notifications/"):
                return None
            if method == "initialize":
                proto = params.get("protocolVersion") or "2025-03-26"
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": proto,
                        "capabilities": {"tools": {"listChanged": False}},
                        "serverInfo": {"name": "reshadow-vast-mcp", "version": "1.0.0"},
                    },
                }
            if method == "ping":
                return {"jsonrpc": "2.0", "id": req_id, "result": {}}
            if method == "tools/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
            if method == "resources/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}
            if method == "prompts/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}
            if method == "tools/call":
                name = params.get("name", "")
                args = params.get("arguments") or {}
                try:
                    text = dispatch_tool(name, args)
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": text}], "isError": False},
                    }
                except Exception as e:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {"content": [{"type": "text", "text": f"ERROR: {e}"}], "isError": True},
                    }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }

    return McpHandler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--token-file", default="/workspace/reshadow_v5/runs/league_v5p1_d192/.mcp_token")
    args = ap.parse_args()

    tf = Path(args.token_file)
    if tf.is_file() and tf.read_text(encoding="utf-8").strip():
        token = tf.read_text(encoding="utf-8").strip()
    else:
        token = secrets.token_urlsafe(24)
        tf.parent.mkdir(parents=True, exist_ok=True)
        tf.write_text(token + "\n", encoding="utf-8")
        os.chmod(tf, 0o600)

    server = ThreadingHTTPServer((args.host, args.port), make_handler(token))
    print(f"[mcp] Listening on http://{args.host}:{args.port}/mcp (token_file={tf})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
