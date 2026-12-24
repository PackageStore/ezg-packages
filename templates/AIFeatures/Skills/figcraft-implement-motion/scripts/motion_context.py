#!/usr/bin/env python3
"""Motion context of a saved FigCraft file: every prototype interaction, its timing and easing,
and for state-to-state transitions the per-layer property changes between the two states.

Usage: python3 motion_context.py <file.figcraft> [--root <node id>] > motion.json

It runs `figcraft-cli run` read-only (no --out), so the file is not changed. Save the document
first (`save_file`) when you work on an open MCP document.
"""
import json
import os
import subprocess
import sys

CLI = os.path.expanduser("~/.local/bin/figcraft-cli")
KEYS = ["x", "y", "width", "height", "rotation", "opacity", "cornerRadius", "fills", "strokes",
        "strokeWeight", "effects", "visible", "characters", "fontSize"]
DEFAULTS = {"rotation": 0.0, "opacity": 1.0, "visible": True, "cornerRadius": 0.0}
CSS = {"linear": "linear", "easeIn": "ease-in", "easeOut": "ease-out", "easeInOut": "ease-in-out"}


def run(steps, path):
    with open(os.path.join(os.environ.get("TMPDIR", "/tmp"), "motion_context_steps.json"), "w") as f:
        json.dump(steps, f)
        name = f.name
    out = subprocess.run(["perl", "-e", "alarm 120; exec @ARGV", CLI, "run", name, "--in", path],
                         capture_output=True, text=True)
    lines = [json.loads(l) for l in out.stdout.splitlines() if l.startswith("{")]
    bad = [l for l in lines if not l.get("ok")]
    if bad or out.returncode:
        raise SystemExit("figcraft-cli run failed: %s %s" % (bad, out.stderr.strip()))
    return [l["result"] for l in lines]


def walk(node, path, parent, index):
    node["_path"] = path
    node["_parent"] = parent
    index[node["id"]] = node
    for c in node.get("children", []):
        walk(c, path + [c.get("name", "")], node, index)


def state_root(node):
    """The layer whose whole look is the 'state': nearest variant (component) or top-level frame."""
    n = node
    while n["_parent"] is not None:
        if n.get("type") == "COMPONENT" or n["_parent"].get("type") == "PAGE":
            return n
        n = n["_parent"]
    return n


def flat(root):
    out = {}

    def go(n, rel):
        out[rel] = n
        for c in n.get("children", []):
            go(c, rel + "/" + c.get("name", ""))

    go(root, "")
    return out


def easing_out(e):
    if isinstance(e, dict) and "customBezier" in e:
        b = e["customBezier"]
        css = "cubic-bezier(%s, %s, %s, %s)" % (b["x1"], b["y1"], b["x2"], b["y2"])
        return {"easing": e, "css": css, "motion": {"ease": [b["x1"], b["y1"], b["x2"], b["y2"]]}}
    if isinstance(e, dict) and "customSpring" in e:
        s = e["customSpring"]
        return {"easing": e, "css": None,
                "motion": {"type": "spring", "mass": s["mass"], "stiffness": s["stiffness"], "damping": s["damping"]}}
    if e in CSS:
        return {"easing": e, "css": CSS[e], "motion": {"ease": e}, "exact": False,
                "note": "FigCraft named preset; its exact curve is not reported. Ask for customBezier if it must match."}
    return {"easing": e, "css": None, "motion": None, "exact": False,
            "note": "FigCraft named preset (back or spring); no exact values reported. Ask for customBezier or customSpring."}


def main():
    path = os.path.abspath(sys.argv[1])
    root_id = int(sys.argv[sys.argv.index("--root") + 1]) if "--root" in sys.argv else None
    pages = run([{"command": "page.list", "params": {}}], path)[0]
    page_ids = [p["id"] for p in (pages if isinstance(pages, list) else pages.get("pages", []))]
    trees = run([{"command": "node.get", "params": {"id": i}} for i in page_ids], path)
    # A page comes back shallow; each top-level layer comes back with its whole subtree.
    for t in trees:
        tops = [c["id"] for c in t.get("children", [])]
        if tops:
            t["children"] = run([{"command": "node.get", "params": {"id": i}} for i in tops], path)
    index = {}
    for t in trees:
        walk(t, [t.get("name", "")], None, index)
    scope = set()
    if root_id is not None:
        def mark(n):
            scope.add(n["id"])
            for c in n.get("children", []):
                mark(c)
        mark(index[root_id])

    result = []
    for n in index.values():
        if root_id is not None and n["id"] not in scope:
            continue
        for k, it in enumerate(n.get("interactions", [])):
            entry = {"layer": {"id": n["id"], "name": n.get("name"), "path": "/".join(n["_path"][1:])},
                     "index": k, "trigger": it.get("trigger"), "actions": it.get("actions"),
                     "transition": it.get("transition"), "duration_ms": it.get("duration_ms"),
                     "delay_ms": it.get("delay_ms")}
            if "easing" in it:
                entry.update(easing_out(it["easing"]))
            for a in it.get("actions", []):
                dest = index.get(a.get("dest"))
                if not dest or a.get("type") not in ("navigate", "changeTo", "swapOverlay"):
                    continue
                src_root = state_root(n)
                a_map, b_map = flat(src_root), flat(dest)
                changes = []
                for rel in sorted(set(a_map) & set(b_map)):
                    diff = {}
                    for key in KEYS:
                        va = a_map[rel].get(key, DEFAULTS.get(key))
                        vb = b_map[rel].get(key, DEFAULTS.get(key))
                        if rel == "" and key in ("x", "y"):
                            continue  # the state frames themselves sit at different canvas spots
                        if va != vb:
                            diff[key] = [va, vb]
                    if diff:
                        changes.append({"path": rel or "(state root)", "from_id": a_map[rel]["id"],
                                        "to_id": b_map[rel]["id"], "changes": diff})
                entry.setdefault("states", []).append({
                    "from": {"id": src_root["id"], "name": src_root.get("name")},
                    "to": {"id": dest["id"], "name": dest.get("name")},
                    "changed": changes,
                    "enters": sorted(set(b_map) - set(a_map)),
                    "exits": sorted(set(a_map) - set(b_map)),
                })
            result.append(entry)
    json.dump({"file": path, "interactions": result}, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
