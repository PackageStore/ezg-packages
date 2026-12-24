#!/usr/bin/env python3
"""psd-to-figma's registry_add.py, taking FigCraft layer ids too: FigCraft ids are integers ("12"),
which the Figma id check (\\d+:\\d+) refuses. Same arguments, files and exit codes. It keeps the name
registry_add.py so figma_build_save.py, run through figcraft_build_save.py, calls this one.

    python3 registry_add.py --data-dir <data> component --entry <json>
"""
import importlib.util
import os
import re
import sys

def _skill_scripts(skill):
    local = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), skill, "scripts")
    return local if os.path.isdir(local) else os.path.expanduser(f"~/.claude/skills/{skill}/scripts")
_ORIGINAL = os.path.join(_skill_scripts("psd-to-figma"), "registry_add.py")
sys.path.insert(0, os.path.dirname(_ORIGINAL))
_spec = importlib.util.spec_from_file_location("psd_to_figma_registry_add", _ORIGINAL)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
_mod.ID_RE = re.compile(r"^(\d+|\d+:\d+)$")
globals().update({k: v for k, v in vars(_mod).items() if not k.startswith("__")})

if __name__ == "__main__":
    sys.exit(_mod.main())
