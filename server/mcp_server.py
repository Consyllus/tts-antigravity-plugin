"""Thin, hot-reloading JSON-RPC 2.0 stdio MCP server for the TTS Studio (tts-studio) plugin.

Pure Python 3 standard library. Watches server/tts_handler.py for live reloads
(both before every tools/list & tools/call and via a background 2s watcher that
emits notifications/tools/list_changed) and reads server/ui/audit_app.html fresh
from disk on every resources/read.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import threading
import time
import traceback
from pathlib import Path
from typing import Any

# Prevent stale .pyc files from interfering with rapid sub-second hot reloads.
sys.dont_write_bytecode = True

# Ensure UTF-8 stdio on Windows so CJK / Unicode characters never fail under GBK.
for _stream in (sys.stdin, sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

HANDLER_PATH = SERVER_DIR / "tts_handler.py"
DEFAULT_UI_PATH = SERVER_DIR / "ui" / "audit_app.html"
UI_RESOURCE_URI = "ui://gemini-tts/audit.html"
UI_MIME_TYPE = "text/html;profile=mcp-app"

_stdout_lock = threading.Lock()
_reload_lock = threading.Lock()
_initialized_event = threading.Event()
_shutdown_event = threading.Event()

_handler_module: Any = None
_loaded_mtime_ns: int = -1
_last_failed_mtime_ns: int = -1
_last_reload_error: str | None = None


def _log_err(msg: str) -> None:
    try:
        sys.stderr.write(f"[gemini-tts-mcp] {msg}\n")
        sys.stderr.flush()
    except Exception:
        pass


def send_jsonrpc(message: dict[str, Any]) -> None:
    line = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
    with _stdout_lock:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()


def send_result(req_id: Any, result: Any) -> None:
    send_jsonrpc({"jsonrpc": "2.0", "id": req_id, "result": result})


def send_error(req_id: Any, code: int, message: str, data: Any = None) -> None:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    send_jsonrpc({"jsonrpc": "2.0", "id": req_id, "error": err})


def _get_handler_mtime_ns() -> int:
    try:
        return HANDLER_PATH.stat().st_mtime_ns
    except OSError:
        return -1


def ensure_handler_loaded(notify_if_changed: bool = False) -> tuple[Any, bool]:
    """Load or hot-reload tts_handler.py safely. Returns (module_or_None, did_reload)."""
    global _handler_module, _loaded_mtime_ns, _last_failed_mtime_ns, _last_reload_error

    did_reload = False
    with _reload_lock:
        mtime = _get_handler_mtime_ns()
        if _handler_module is None:
            try:
                _handler_module = importlib.import_module("tts_handler")
                _loaded_mtime_ns = mtime
                _last_failed_mtime_ns = -1
                _last_reload_error = None
            except Exception:
                _last_failed_mtime_ns = mtime
                _last_reload_error = traceback.format_exc()
                _log_err(f"Initial load of tts_handler.py failed:\n{_last_reload_error}")
                return None, False
        elif mtime != -1 and mtime != _loaded_mtime_ns and mtime != _last_failed_mtime_ns:
            try:
                importlib.invalidate_caches()
                _handler_module = importlib.reload(_handler_module)
                _loaded_mtime_ns = mtime
                _last_failed_mtime_ns = -1
                _last_reload_error = None
                did_reload = True
                _log_err("Hot-reloaded tts_handler.py successfully.")
            except Exception:
                _last_failed_mtime_ns = mtime
                _last_reload_error = traceback.format_exc()
                _log_err(f"Hot-reload of tts_handler.py failed (keeping previous module):\n{_last_reload_error}")

    if did_reload and notify_if_changed and _initialized_event.is_set():
        send_jsonrpc({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"})

    return _handler_module, did_reload


def _watcher_loop() -> None:
    try:
        interval = float(os.environ.get("GEMINI_TTS_RELOAD_POLL_SECONDS", "2.0"))
        interval = max(0.1, min(interval, 10.0))
    except ValueError:
        interval = 2.0

    while not _shutdown_event.wait(interval):
        try:
            ensure_handler_loaded(notify_if_changed=True)
        except Exception as exc:
            _log_err(f"Watcher error: {exc}")


def _resolve_ui_html_path() -> Path:
    override = os.environ.get("GEMINI_TTS_APP_HTML", "").strip()
    if override:
        return Path(override).expanduser()
    return DEFAULT_UI_PATH


def _read_ui_html() -> str:
    path = _resolve_ui_html_path()
    if not path.is_file():
        return (
            "<!doctype html><html><body style='font-family:system-ui;padding:16px'>"
            "<h3>Gemini TTS Audit UI not built yet</h3>"
            f"<p>Expected HTML file at <code>{path}</code>.</p>"
            "</body></html>"
        )
    return path.read_text(encoding="utf-8")


def _handle_request(msg: dict[str, Any]) -> None:
    method = msg.get("method")
    req_id = msg.get("id")
    has_id = "id" in msg
    params = msg.get("params")
    if not isinstance(params, dict):
        params = {}

    # Notifications (no id)
    if not has_id:
        if method == "notifications/initialized":
            _initialized_event.set()
        return

    if not isinstance(method, str):
        send_error(req_id, -32600, "Invalid Request: missing method.")
        return

    if method == "initialize":
        proto = str(params.get("protocolVersion") or "2025-03-26")
        send_result(
            req_id,
            {
                "protocolVersion": proto,
                "capabilities": {
                    "tools": {"listChanged": True},
                    "resources": {},
                },
                "serverInfo": {
                    "name": "tts-studio",
                    "version": "1.0.0",
                },
            },
        )
        return

    if method == "ping":
        send_result(req_id, {})
        return

    if method == "tools/list":
        handler, _ = ensure_handler_loaded(notify_if_changed=True)
        if handler is None:
            send_error(req_id, -32603, f"tts_handler failed to load: {_last_reload_error}")
            return
        try:
            tools = handler.get_tools()
            send_result(req_id, {"tools": tools})
        except Exception as exc:
            send_error(req_id, -32603, f"tools/list error: {exc}")
        return

    if method == "tools/call":
        handler, _ = ensure_handler_loaded(notify_if_changed=True)
        if handler is None:
            send_result(
                req_id,
                {
                    "content": [{"type": "text", "text": f"tts_handler.py failed to load:\n{_last_reload_error}"}],
                    "isError": True,
                },
            )
            return
        tool_name = params.get("name")
        tool_args = params.get("arguments")
        if not isinstance(tool_name, str) or not tool_name:
            send_error(req_id, -32602, "Invalid params: missing tool name.")
            return
        try:
            result = handler.call_tool(tool_name, tool_args if isinstance(tool_args, dict) else {})
            send_result(req_id, result)
        except Exception as exc:
            _log_err(f"Unhandled error in tool '{tool_name}':\n{traceback.format_exc()}")
            send_result(
                req_id,
                {
                    "content": [{"type": "text", "text": f"Tool '{tool_name}' failed: {exc}"}],
                    "isError": True,
                },
            )
        return

    if method == "resources/list":
        send_result(
            req_id,
            {
                "resources": [
                    {
                        "uri": UI_RESOURCE_URI,
                        "name": "Gemini TTS Audit",
                        "description": "Read-only visual parameter audit and audio playback inspector for Gemini 3.8 Flash TTS.",
                        "mimeType": UI_MIME_TYPE,
                        "_meta": {"ui": {"prefersBorder": False}},
                    }
                ]
            },
        )
        return

    if method == "resources/templates/list":
        send_result(req_id, {"resourceTemplates": []})
        return

    if method == "resources/read":
        uri = params.get("uri")
        if uri != UI_RESOURCE_URI:
            send_error(req_id, -32602, f"Unknown resource URI: {uri}")
            return
        try:
            html_text = _read_ui_html()
            send_result(
                req_id,
                {
                    "contents": [
                        {
                            "uri": UI_RESOURCE_URI,
                            "mimeType": UI_MIME_TYPE,
                            "text": html_text,
                            "_meta": {"ui": {"prefersBorder": False}},
                        }
                    ]
                },
            )
        except Exception as exc:
            send_error(req_id, -32603, f"Failed to read UI resource: {exc}")
        return

    if method == "prompts/list":
        send_result(req_id, {"prompts": []})
        return

    send_error(req_id, -32601, f"Method not found: {method}")


def main() -> None:
    ensure_handler_loaded(notify_if_changed=False)
    watcher = threading.Thread(target=_watcher_loop, name="tts-handler-watcher", daemon=True)
    watcher.start()

    try:
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                send_error(None, -32700, f"Parse error: {exc}")
                continue
            if not isinstance(msg, dict):
                send_error(None, -32600, "Invalid Request: expected JSON object.")
                continue
            _handle_request(msg)
    except KeyboardInterrupt:
        pass
    finally:
        _shutdown_event.set()


if __name__ == "__main__":
    main()
