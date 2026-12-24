#!/usr/bin/env python3
"""Stop hook of the figcraft-to-unity skill: the figma-to-unity gate (a local bridge source changed in
this session and no passing visual check is newer), run for com.ezg.figcraft-bridge first and then for
com.ezg.figma-bridge (the older offline route). The gate logic stays in one place:
figma-to-unity/scripts/check_gate.py."""
import contextlib
import io
import os
import sys

def _skill_scripts(skill):
    local = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), skill, "scripts")
    return local if os.path.isdir(local) else os.path.expanduser(f"~/.claude/skills/{skill}/scripts")
sys.path.insert(0, _skill_scripts("figma-to-unity"))
try:
    import check_gate as gate
except Exception:  # a broken gate must never trap a session
    sys.exit(0)

CONFIGS = [
    {"PACKAGE": "com.ezg.figcraft-bridge", "REPORT_DIR": "FigCraftVisualCheck", "BRIDGE_LABEL": "FigCraft bridge",
     "ROUNDTRIP": "the project's headless FigCraft import of that screen (bridge visual check on)"},
    {"PACKAGE": "com.ezg.figma-bridge", "REPORT_DIR": "FigmaVisualCheck", "BRIDGE_LABEL": "Figma bridge",
     "ROUNDTRIP": "python3 .claude/skills/figcraft-to-unity/scripts/figcraft_roundtrip.py <screen prefab> "
                  "--file <the .figcraft file>"},
]


def main():
    event = sys.stdin.read()
    for config in CONFIGS:
        for name, value in config.items():
            setattr(gate, name, value)
        sys.stdin = io.StringIO(event)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = gate.main()
        if out.getvalue().strip():
            sys.stdout.write(out.getvalue())
            return code
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # the gate must never trap a session
        print(f"[check_gate] skipped: {error}", file=sys.stderr)
        sys.exit(0)
