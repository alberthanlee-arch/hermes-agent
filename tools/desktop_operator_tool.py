#!/usr/bin/env python3
"""Native Hermes tools for Bert's local macOS desktop operator helper."""

import json
import subprocess
import sys
from pathlib import Path

from tools.registry import registry

_HELPER = Path.home() / ".hermes" / "bin" / "hermes-macos-operator"
_WRAPPER = Path.home() / ".hermes" / "bin" / "hermes-desktop"


def _check_desktop_requirements() -> bool:
    return sys.platform == "darwin" and _HELPER.exists() and _WRAPPER.exists()


def _run_json(cmd: list[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        payload = {"error": result.stderr.strip() or result.stdout.strip() or "desktop helper failed", "command": cmd}
        return json.dumps(payload)
    stdout = result.stdout.strip()
    if not stdout:
        return json.dumps({"ok": True, "command": cmd})
    try:
        parsed = json.loads(stdout)
    except json.JSONDecodeError:
        parsed = {"raw_output": stdout, "command": cmd}
    return json.dumps(parsed)


DESKTOP_CONTROL_SCHEMA = {
    "name": "desktop_control",
    "description": "Native macOS desktop control for Bert's machine. Inspect permissions/apps, open privacy panes, control Notes/Mail/Obsidian/Chrome flows, manage browser debug, and read desktop action history.",
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": [
                    "apps", "permission_status", "open_privacy", "open_app", "focus_app",
                    "notes_create", "notes_search", "mail_compose",
                    "obsidian_open", "obsidian_new",
                    "chrome_open", "browser_debug_open", "browser_debug_status", "chrome_tabs",
                    "history"
                ]
            },
            "app": {"type": "string"},
            "pane": {"type": "string", "description": "For open_privacy: accessibility, automation, screen, microphone, or full-disk"},
            "title": {"type": "string"},
            "body": {"type": "string"},
            "query": {"type": "string"},
            "subject": {"type": "string"},
            "to": {"type": "string"},
            "vault": {"type": "string"},
            "note": {"type": "string"},
            "content": {"type": "string"},
            "url": {"type": "string"},
            "browser": {"type": "string"},
            "port": {"type": "integer", "default": 9222},
            "limit": {"type": "integer", "default": 20}
        },
        "required": ["action"]
    }
}

DESKTOP_WORKFLOW_SCHEMA = {
    "name": "desktop_workflow",
    "description": "Run higher-level desktop workflows on Bert's Mac with safe modes: observe, draft, or execute. Supports capture briefs, mail-from-file drafts, Apple Notes to Obsidian sync, and Obsidian capture bundles.",
    "parameters": {
        "type": "object",
        "properties": {
            "mode": {"type": "string", "enum": ["observe", "draft", "execute"]},
            "workflow": {"type": "string", "enum": ["capture-brief", "mail-from-file", "notes-to-obsidian", "obsidian-capture"]},
            "target": {"type": "string", "description": "For observe mode: apps, permissions, or chrome"},
            "url": {"type": "string"},
            "browser": {"type": "string"},
            "note_path": {"type": "string"},
            "note_text": {"type": "string"},
            "screenshot_path": {"type": "string"},
            "source_path": {"type": "string"},
            "subject": {"type": "string"},
            "to": {"type": "string"},
            "title": {"type": "string"},
            "body": {"type": "string"},
            "vault": {"type": "string"},
            "obsidian_note": {"type": "string"},
            "port": {"type": "integer", "default": 9222}
        },
        "required": ["mode"]
    }
}

DESKTOP_HISTORY_SCHEMA = {
    "name": "desktop_history",
    "description": "Read recent desktop operator audit history from Bert's local macOS helper log.",
    "parameters": {
        "type": "object",
        "properties": {
            "limit": {"type": "integer", "default": 20}
        }
    }
}


def _handle_desktop_control(args, **_kw):
    action = args.get("action", "")
    cmd = [str(_HELPER)]
    if action == "apps":
        cmd += ["apps"]
    elif action == "permission_status":
        cmd += ["permission-status"]
    elif action == "open_privacy":
        cmd += ["open-privacy", args.get("pane", "")]
    elif action == "open_app":
        cmd += ["open", "--app", args.get("app", "")]
    elif action == "focus_app":
        cmd += ["focus", args.get("app", "")]
    elif action == "notes_create":
        cmd += ["notes-create", args.get("title", ""), args.get("body", "")]
    elif action == "notes_search":
        cmd += ["notes-search", args.get("query", "")]
    elif action == "mail_compose":
        cmd += ["mail-compose", args.get("subject", "")]
        if args.get("to"):
            cmd += ["--to", args["to"]]
        if args.get("body"):
            cmd += ["--body", args["body"]]
    elif action == "obsidian_open":
        cmd += ["obsidian-open", args.get("vault", ""), args.get("note", "")]
    elif action == "obsidian_new":
        cmd += ["obsidian-new", args.get("vault", ""), args.get("note", ""), args.get("content", "")]
    elif action == "chrome_open":
        cmd += ["chrome-open", args.get("url", "")]
        if args.get("browser"):
            cmd += ["--browser", args["browser"]]
    elif action == "browser_debug_open":
        cmd += ["browser-debug-open", args.get("url", ""), "--port", str(args.get("port", 9222))]
    elif action == "browser_debug_status":
        cmd += ["browser-debug-status", "--port", str(args.get("port", 9222))]
    elif action == "chrome_tabs":
        cmd += ["chrome-tabs", "--port", str(args.get("port", 9222))]
    elif action == "history":
        cmd += ["history", "--limit", str(args.get("limit", 20))]
    else:
        return json.dumps({"error": f"Unknown desktop_control action: {action}"})
    return _run_json(cmd)



def _handle_desktop_workflow(args, **_kw):
    mode = args.get("mode", "")
    cmd = [str(_WRAPPER)]
    if mode == "observe":
        cmd += ["observe", args.get("target", "apps")]
        cmd += ["--port", str(args.get("port", 9222))]
    elif mode == "draft":
        workflow = args.get("workflow", "")
        cmd += ["draft", workflow]
        flag_map = {
            "url": "--url", "browser": "--browser", "note_path": "--note-path",
            "screenshot_path": "--screenshot-path", "source_path": "--source-path",
            "subject": "--subject", "title": "--title", "vault": "--vault",
            "obsidian_note": "--obsidian-note",
        }
        for key, flag in flag_map.items():
            value = args.get(key)
            if value:
                cmd += [flag, str(value)]
    elif mode == "execute":
        workflow = args.get("workflow", "")
        cmd += ["execute", workflow]
        flag_map = {
            "url": "--url", "browser": "--browser", "note_path": "--note-path",
            "note_text": "--note-text", "screenshot_path": "--screenshot-path",
            "source_path": "--source-path", "subject": "--subject", "to": "--to",
            "title": "--title", "body": "--body", "vault": "--vault",
            "obsidian_note": "--obsidian-note",
        }
        for key, flag in flag_map.items():
            value = args.get(key)
            if value:
                cmd += [flag, str(value)]
    else:
        return json.dumps({"error": f"Unknown desktop_workflow mode: {mode}"})
    return _run_json(cmd)



def _handle_desktop_history(args, **_kw):
    return _run_json([str(_HELPER), "history", "--limit", str(args.get("limit", 20))])


registry.register(
    name="desktop_control",
    toolset="desktop",
    schema=DESKTOP_CONTROL_SCHEMA,
    handler=_handle_desktop_control,
    check_fn=_check_desktop_requirements,
    emoji="🖥️",
)
registry.register(
    name="desktop_workflow",
    toolset="desktop",
    schema=DESKTOP_WORKFLOW_SCHEMA,
    handler=_handle_desktop_workflow,
    check_fn=_check_desktop_requirements,
    emoji="🧭",
)
registry.register(
    name="desktop_history",
    toolset="desktop",
    schema=DESKTOP_HISTORY_SCHEMA,
    handler=_handle_desktop_history,
    check_fn=_check_desktop_requirements,
    emoji="📝",
)
