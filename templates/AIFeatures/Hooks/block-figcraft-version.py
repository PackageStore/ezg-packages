#!/usr/bin/env python3
"""Block FigCraft embedded version commands (file.saveVersion / version.autosave) user-wide.

Git tracks .figcraft history; embedded versions pin replaced images and bloat archives.
"""

from __future__ import annotations

import json
import sys

BLOCKED = {"file.saveVersion", "version.autosave"}


def contains_blocked(tool_input: dict) -> str | None:
    cmd = tool_input.get("command")
    if isinstance(cmd, str) and cmd in BLOCKED:
        return cmd
    commands = tool_input.get("commands")
    if isinstance(commands, list):
        for step in commands:
            if isinstance(step, dict) and step.get("command") in BLOCKED:
                return str(step.get("command"))
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    tool_input = payload.get("tool_input") or {}
    hit = contains_blocked(tool_input)
    if hit:
        sys.stderr.write(
            f"Blocked `{hit}`: embedded FigCraft version history is disabled user-wide "
            "(git already tracks versions; embedded versions pin dead images and bloat .figcraft).\n"
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
