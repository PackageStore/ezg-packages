#!/usr/bin/env python3
"""psd-to-figma's figma_build_save.py for a figcraft-build result: records the frame and layer ids
(node_ids), registers each nine-slice it applied and adds the frame to the extract config. The
figcraft-build result has the figma-build shape, so only the registry call changes: it goes to this
folder's registry_add.py, which takes FigCraft's integer ids.

    python3 figcraft_build_save.py --data-dir <data> --in <result.json> [--dry-run]
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
def _skill_scripts(skill):
    local = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), skill, "scripts")
    return local if os.path.isdir(local) else os.path.expanduser(f"~/.claude/skills/{skill}/scripts")
sys.path.insert(1, _skill_scripts("psd-to-figma"))
import figma_build_save as fbs  # noqa: E402

fbs.SCRIPTS = HERE

if __name__ == "__main__":
    sys.exit(fbs.main())
