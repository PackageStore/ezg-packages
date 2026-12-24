#!/usr/bin/env python3
"""One round of the FigCraft-to-Unity round trip: export the FigCraft file as the bridge's offline
input, re-import it offline, then score the screen prefab against FigCraft's own render of the frame.

The Unity side (MCP over HTTP, the import, the visual check) is the figma-to-unity skill's
roundtrip.py, imported, not copied. Standard library only.

    python3 figcraft_roundtrip.py Assets/_Project/UI/Screens/Shop.prefab --file design/game.figcraft
    python3 figcraft_roundtrip.py Assets/_Project/UI/Screens/Shop.prefab --file design/game.figcraft --clean

--file / --attach   export first (figcraft_to_rest.mjs); without either, score what is on disk
--import none       skip the import, only score (default: offline)
--clean             delete the screen prefab and its sidecar first (last round of a fix)

Exit code: 0 every container passes, 1 a container is below its pass score, 2 the round could not run.
There is no online mode: the bridge's online sync only talks to api.figma.com.
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
def _skill_scripts(skill):
    local = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), skill, "scripts")
    return local if os.path.isdir(local) else os.path.expanduser(f"~/.claude/skills/{skill}/scripts")
sys.path.insert(0, _skill_scripts("figma-to-unity"))
import roundtrip as rt  # noqa: E402

EXPORTER = os.path.join(HERE, "figcraft_to_rest.mjs")


def export(root, args):
    cmd = ["node", EXPORTER, "--unity", root]
    if args.file:
        cmd += ["--file", os.path.abspath(args.file)]
    else:
        cmd += ["--attach", str(args.attach)]
        if args.document:
            cmd += ["--document", args.document]
    for flag, value in (("--root", args.root), ("--fills", args.fills), ("--doc-name", args.doc_name),
                        ("--screens-page", args.screens_page)):
        if value:
            cmd += [flag, value]
    for pair in args.prefab or []:
        cmd += ["--prefab", pair]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        raise rt.RoundError(f"FigCraft export failed: {done.stderr.strip() or done.stdout.strip()}")
    print(done.stdout.strip(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("screen", help="Screen prefab path, e.g. Assets/_Project/UI/Screens/Shop.prefab")
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--file", help="the .figcraft file to export")
    src.add_argument("--attach", nargs="?", const=7980, type=int, help="export from the running FigCraft app")
    parser.add_argument("--document", help="with --attach: the open file (id or path)")
    parser.add_argument("--root", help="the bridge's AssetsRootFolder (default Assets/_Project/UI)")
    parser.add_argument("--fills", help="the bridge's ImageFillFolder (default <root>/Sprites)")
    parser.add_argument("--doc-name", help="document name; picks <ImageFillFolder>/<name>")
    parser.add_argument("--screens-page", help="page that holds the screens (default Screens)")
    parser.add_argument("--prefab", action="append", help="Frame=Prefab when a ScreenNameOverrides row renames it")
    parser.add_argument("--import", dest="import_mode", choices=["none", "offline"], default="offline")
    parser.add_argument("--clean", action="store_true", help="delete the screen prefab and its sidecar first")
    parser.add_argument("--pass-score", type=float, default=0.85)
    parser.add_argument("--text-pass-score", type=float, default=0.75)
    parser.add_argument("--timeout", type=int, default=1800, help="seconds to wait for the import")
    parser.add_argument("--mcp-url", default=os.environ.get("UNITY_MCP_URL", rt.DEFAULT_MCP_URL))
    parser.add_argument("--unity-instance", help="Name@hash or project name when several editors are open")
    args = parser.parse_args()

    try:
        root = rt.project_root(os.getcwd())
        screen = args.screen.replace("\\", "/")
        if not screen.startswith("Assets/"):
            raise rt.RoundError("Pass the screen prefab as an Assets/... path")
        if args.file or args.attach:
            export(root, args)
        unity = rt.UnityMcp(args.mcp_url)
        unity.connect()
        rt.select_instance(unity, root, args.unity_instance)
        if args.clean:
            if args.import_mode == "none":
                raise rt.RoundError("--clean deletes the prefab, so it needs --import offline")
            sidecar = os.path.splitext(screen)[0] + ".instances.json"
            unity.csharp(f"UnityEditor.AssetDatabase.DeleteAsset({rt.cs_string(screen)}); "
                         f"UnityEditor.AssetDatabase.DeleteAsset({rt.cs_string(sidecar)}); return \"ok\";", retries=1)
            print(f"[roundtrip] deleted {screen} and its sidecar", flush=True)
        if args.import_mode == "offline":
            rt.run_import(unity, "offline", args.timeout)
        name = os.path.splitext(os.path.basename(screen))[0]
        reference = os.path.join(root, "Library", "FigmaVisualCheck", name, "figma.png")
        if not os.path.isfile(reference):
            raise rt.RoundError(f"No FigCraft reference at {reference}: export with --file (and --prefab Frame={name} "
                                "when the prefab is renamed)")
        summary = unity.csharp(f"return {rt.CHECK}.Run({rt.cs_string(screen)}, {args.pass_score}f, "
                               f"{args.text_pass_score}f, false).ToString();", retries=1)
        print(summary, flush=True)
        import json
        report_path = os.path.join(root, "Library", "FigmaVisualCheck", name, "report.json")
        with open(report_path, encoding="utf-8") as handle:
            report = json.load(handle)
        low_folder = os.path.join(os.path.dirname(report_path), "low")
        if not report.get("passed") and os.path.isdir(low_folder):
            print("[roundtrip] crops of the failing containers (FigCraft | Unity | difference):")
            for crop in sorted(os.listdir(low_folder)):
                print("  " + os.path.join(low_folder, crop))
        return 0 if report.get("passed") else 1
    except rt.RoundError as error:
        print(f"[roundtrip] {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
