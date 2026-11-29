#!/usr/bin/env python3
"""Gamma vertex colour audit of a whole Unity project, headless.

  python3 <bridge>/Tools~/figcraft_gamma.py                        # audit Assets, change nothing
  python3 <bridge>/Tools~/figcraft_gamma.py --root Assets/Game --fix

In a Linear project every UI canvas needs Canvas.vertexColorAlwaysGammaSpace, or dark UI colours lose their channels
(an import sets it on the screens it writes, not on the game's canvases). Unity runs
FigCraftBridge.Editor.Gamma.GammaAudit.Run in batchmode: canvases in prefabs and scenes with the flag off (--fix turns
it on and saves them), scripts that make a canvas at run time without setting it (file:line, fix by hand), UI shaders
that ignore _UIVertexColorAlwaysGammaSpace (with their materials and users). Report: Library/FigCraftBridge/gamma-audit.json.

Exit 0 = nothing left; 1 = findings left; 2 = could not run.
"""
import argparse
import json
import os
import sys
import time

sys.dont_write_bytecode = True  # no __pycache__ inside the package
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figcraft_import as fi  # noqa: E402

METHOD = "FigCraftBridge.Editor.Gamma.GammaAudit.Run"
REPORT = "Library/FigCraftBridge/gamma-audit.json"


def log(msg):
    print(f"[figcraft_gamma] {msg}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", action="append", default=[], help="folder to check (repeatable, default Assets)")
    ap.add_argument("--fix", action="store_true", help="turn the flag on in the prefabs and scenes found")
    ap.add_argument("--project", default=".", help="Unity project root (default: current folder)")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--unity", help="Unity binary")
    ap.add_argument("--build-target", help="-buildTarget for Unity")
    ap.add_argument("--restore", action="append", default=[], help="path Unity rewrites on open: put back from git")
    ap.add_argument("--clean", action="append", default=[], help="path deleted before and after the run")
    args = ap.parse_args()
    os.chdir(args.project)
    if not os.path.isdir("Assets") or not os.path.isdir("ProjectSettings"):
        fi.die(2, "not a Unity project root (pass --project)")
    if fi.editor_open():
        fi.die(2, "an Editor holds this project (Temp/UnityLockfile): close it, or call GammaAudit.Audit inside it")

    fi.remove(args.clean + ["Temp/__Backupscenes"])
    clean_before = fi.dirty(args.restore)
    if os.path.exists(REPORT):
        os.remove(REPORT)
    os.makedirs(fi.LOG_DIR, exist_ok=True)
    log_path = os.path.join(fi.LOG_DIR, time.strftime("gamma-%Y%m%d-%H%M%S.log"))
    env = dict(os.environ, FCB_GAMMA_ROOTS=",".join(args.root or ["Assets"]), FCB_GAMMA_REPORT=REPORT,
               FCB_GAMMA_FIX="1" if args.fix else "0")
    cmd = [fi.unity_binary(args.unity), "-batchmode", "-projectPath", os.getcwd(), "-executeMethod", METHOD]
    if args.build_target:
        cmd += ["-buildTarget", args.build_target]
    log(f"Unity batch (limit {args.timeout} s), log {log_path}")

    def on_line(line, t):
        if line.startswith("[FigCraftGamma]") or "error CS" in line or "Scripts have compiler errors" in line:
            print(f"  {t:6.1f} {line.rstrip()}", flush=True)

    code, elapsed = fi.launch(cmd, env, log_path, args.timeout, on_line)
    restored = fi.restore(args.restore, clean_before)
    fi.remove(args.clean)
    if restored:
        log(f"put back from git ({len(restored)}): {', '.join(restored)}")
    report = fi.read_json(REPORT)
    if not report:
        log("no report (the batch method did not run: compile error?)")
        return 2
    off = report.get("canvasesOff", [])
    print(f"  canvases with the flag off: {len(off)} ({sum(1 for c in off if c.get('fixedNow'))} turned on)")
    for c in off[:60]:
        print(f"    {'fixed ' if c.get('fixedNow') else ''}{c['asset']}  {c['path']}")
    scripts = report.get("runtimeCanvasScripts", [])
    print(f"  run-time canvases without the flag: {len(scripts)}")
    for s in scripts[:60]:
        print("    " + s)
    shaders = report.get("unawareShaders", [])
    print(f"  UI shaders that ignore _UIVertexColorAlwaysGammaSpace: {len(shaders)}")
    for s in shaders:
        print(f"    {s['shader']}: {', '.join(s['materials'][:5])}")
        for u in s["users"][:3]:
            print("      " + u)
    log(f"Unity {elapsed:.1f} s · exit {code} · report {REPORT}")
    return code if code in (0, 1) else 2


if __name__ == "__main__":
    sys.exit(main())
