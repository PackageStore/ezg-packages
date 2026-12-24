#!/usr/bin/env python3
"""Run a Tools~ script of the com.ezg.figcraft-bridge version the project's manifest pins.

  python3 .claude/skills/figcraft-to-unity/scripts/bridge_tool.py <script> [args...]
  python3 .claude/skills/figcraft-to-unity/scripts/bridge_tool.py figcraft_skin.py Screen-Shop --art-folder Assets/Game/UI/Skin --git-add
  python3 .claude/skills/figcraft-to-unity/scripts/bridge_tool.py --path          # print the Tools~ folder

<script> is a file name in the package's Tools~ (figcraft_import.py, figcraft_skin.py, figcraft_bindtags.py, figcraft_kitlib.py,
figcraft_text_clearance.py, figcraft_gamma.py), with or without .py. Run at the Unity project root. The package comes from the
manifest's `file:` folder, else Library/PackageCache at the locked version; when the cache lacks it, one batch Unity run resolves
packages first (refused while an Editor holds the project: let that Editor resolve it). Project flags (build target, files Unity
rewrites on open) are passed on unchanged: put them in the project's own docs or a one-line shell alias, not in a wrapper script.
Exit code = the script's; 2 when the script cannot be found.
"""
import glob
import json
import os
import re
import subprocess
import sys

PACKAGE = "com.ezg.figcraft-bridge"


def die(msg):
    print(f"[bridge_tool] {msg}", file=sys.stderr)
    sys.exit(2)


def manifest_ref():
    try:
        with open("Packages/manifest.json", encoding="utf-8") as fh:
            return json.load(fh)["dependencies"].get(PACKAGE, "")
    except (OSError, ValueError, KeyError):
        die("no Packages/manifest.json here: run at the Unity project root")


def locked_version(ref):
    try:
        with open("Packages/packages-lock.json", encoding="utf-8") as fh:
            return json.load(fh)["dependencies"].get(PACKAGE, {}).get("version", ref)
    except (OSError, ValueError, KeyError):
        return ref


def cached(version):
    for folder in glob.glob(f"Library/PackageCache/{PACKAGE}@*"):
        try:
            with open(os.path.join(folder, "package.json"), encoding="utf-8") as fh:
                if json.load(fh).get("version") == version:
                    return os.path.join(folder, "Tools~")
        except (OSError, ValueError):
            continue
    return None


def editor_open():
    lock = os.path.join("Temp", "UnityLockfile")
    if not os.path.exists(lock):
        return False
    return bool(subprocess.run(["lsof", "-t", lock], capture_output=True, text=True).stdout.strip())


def resolve_packages():
    with open("ProjectSettings/ProjectVersion.txt", encoding="utf-8") as fh:
        version = re.search(r"m_EditorVersion:\s*(\S+)", fh.read()).group(1)
    unity = os.environ.get("UNITY_PATH") or f"/Applications/Unity/Hub/Editor/{version}/Unity.app/Contents/MacOS/Unity"
    if not os.path.exists(unity):
        die(f"Unity {version} not found at {unity} (set UNITY_PATH)")
    os.makedirs("Library/FigCraftBridge/logs", exist_ok=True)
    print(f"[bridge_tool] {PACKAGE} not in Library/PackageCache: one batch Unity run to resolve packages", flush=True)
    subprocess.run([unity, "-batchmode", "-quit", "-projectPath", os.getcwd(), "-logFile",
                    "Library/FigCraftBridge/logs/resolve.log"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=900)


def tools_folder():
    ref = manifest_ref()
    if not ref:
        die(f"{PACKAGE} is not in Packages/manifest.json")
    if ref.startswith("file:"):
        # UPM reads a relative file: path from the Packages folder
        folder = ref[5:] if os.path.isabs(ref[5:]) else os.path.normpath(os.path.join("Packages", ref[5:]))
        path = os.path.join(folder, "Tools~")
        return path if os.path.isdir(path) else die(f"no Tools~ in {ref}")
    version = locked_version(ref)
    path = cached(version)
    if path is None:
        if editor_open():
            die(f"the open Editor has not resolved {PACKAGE} {version} yet: let it finish, then run again")
        resolve_packages()
        path = cached(version)
    return path or die(f"{PACKAGE} {version} is not in Library/PackageCache after resolving")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(sys.argv) >= 2 else 2
    folder = tools_folder()
    if sys.argv[1] == "--path":
        print(os.path.abspath(folder))
        return 0
    name = sys.argv[1] if sys.argv[1].endswith(".py") else sys.argv[1] + ".py"
    script = os.path.join(folder, name)
    if not os.path.exists(script):
        die(f"no {name} in {folder}: {', '.join(sorted(os.listdir(folder)))}")
    return subprocess.run([sys.executable, script] + sys.argv[2:]).returncode


if __name__ == "__main__":
    sys.exit(main())
