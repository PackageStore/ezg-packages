#!/usr/bin/env python3
"""Make a State set (Default / Pressed / Hover) from a standalone Default master.

  states.py --file F --component ID [--states Pressed,Hover] [--bg Bg]
            [--pressed-token color/btn/pressed] [--hover-token color/btn/hover] [--pressed-offset 6]

The master nests the plate set as an instance named --bg (default Bg). The script exposes that instance,
renames the master State=Default, adds one variant per state (component.addVariant), names the set after
the master's old name, and lays the variants out in a row where the master stood.
Recipe, colour-agnostic: Pressed moves the content other than Bg down --pressed-offset and lays an
`Overlay` rectangle bound to --pressed-token on Bg; Hover lays an `Overlay` bound to --hover-token.
The overlay is a sibling of Bg, never a fill override on it (a fill override survives a Color swap on the
placed instance and pins the old colour). It copies Bg's box and radius (and radius binding).
Reported in noVisualChange for hand work: no token, no Bg, Bg drawn from image art, padding smaller than
the offset, Bg in the auto-layout flow. Saves the file.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "figcraft-tokens" / "scripts"))
import fc_read as fc  # noqa: E402

ALLOWED = ["Pressed", "Hover"]
GAP, PAD = 20, 30


def own_bg(nodes, root, name):
    for i in fc.descendants(nodes, root, stop_at_instance=True):
        if nodes[i].get("type") == "INSTANCE" and nodes[i]["name"] == name:
            return i
    return None


def parent_of(nodes, i):
    return nodes[i].get("parent")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--file", required=True)
    a.add_argument("--component", type=int, required=True)
    a.add_argument("--states", default="Pressed,Hover")
    a.add_argument("--bg", default="Bg")
    a.add_argument("--pressed-token")
    a.add_argument("--hover-token")
    a.add_argument("--pressed-offset", default="0",
                   help="px float or local number variable name (e.g. 6 or space/tight)")
    args = a.parse_args()
    states = [s.strip() for s in args.states.split(",") if s.strip()]
    bad = [s for s in states if s not in ALLOWED]
    if bad:
        raise SystemExit("states: disallowed State values %s; allowed %s" % (bad, ALLOWED))
    f = args.file
    props, vlist = fc.run([{"command": "component.properties", "params": {"id": args.component}},
                           {"command": "variable.list", "params": {}}], f)
    if props.get("set"):
        raise SystemExit("states: the component is already in a set; pass a standalone Default master (rule 7)")
    pressed_offset = 0.0
    if args.pressed_offset not in (None, "", "0"):
        try:
            pressed_offset = float(args.pressed_offset)
        except ValueError:
            cols = {c["id"]: c for c in vlist.get("collections") or []}
            v = next((v for v in vlist.get("variables") or []
                      if v["name"] == args.pressed_offset and v["resolvedType"] == "number"), None)
            if not v:
                raise SystemExit("states: --pressed-offset %s is neither a number nor a local number variable"
                                 % args.pressed_offset)
            col = cols.get(v["collection"]) or {}
            mode_id = (col.get("modes") or [{}])[0].get("id")
            val = (v.get("values") or {}).get(mode_id, {}).get("value")
            if not isinstance(val, (int, float)):
                raise SystemExit("states: --pressed-offset token %s has non-numeric value %r"
                                 % (args.pressed_offset, val))
            pressed_offset = float(val)
    tokens = {}
    for st, name in (("Pressed", args.pressed_token), ("Hover", args.hover_token)):
        if name and st in states:
            v = next((v for v in vlist["variables"] if v["name"] == name and v["resolvedType"] == "color"), None)
            if not v:
                raise SystemExit("states: %s token %s is not a local colour variable" % (st, name))
            tokens[st] = v["id"]
    nodes = fc.tree(f, [args.component])
    master = nodes[args.component]
    if master.get("type") != "COMPONENT":
        raise SystemExit("states: %s is not a component" % args.component)
    base_name, home = master["name"], (master["x"], master["y"])
    no_change, exposed = [], []
    bg = own_bg(nodes, args.component, args.bg)
    if bg is None:
        no_change.append({"id": args.component, "why": "no %s instance to expose or overlay" % args.bg})
    bg_art = bg is not None and (any(p.get("type") == "image" for p in nodes[bg].get("fills") or []) or (
        nodes[bg].get("kids") and all(nodes[k]["name"].startswith("slice_") for k in nodes[bg]["kids"])))
    steps = []
    if bg is not None:
        steps.append({"command": "component.exposeInstance", "params": {"id": bg, "exposed": True}})
        exposed.append({"id": bg, "name": args.bg})
    steps.append({"command": "node.set", "params": {"ids": [args.component], "name": "State=Default"}})
    for st in states:
        steps.append({"command": "component.addVariant", "as": st,
                      "params": {"id": args.component, "property": "State", "value": st}})
    steps.append({"command": "component.properties", "as": "p", "params": {"id": args.component}})
    steps.append({"command": "node.set", "params": {"ids": [{"$ref": "p", "field": "set"}], "name": base_name}})
    res = fc.run(steps, f, save=True)
    set_id = res[-2]["set"]
    new = {st: r["id"] for st, r in zip(states, res[len(steps) - 2 - len(states):len(steps) - 2])}
    nodes = fc.tree(f, [set_id])
    added, edit = [{"id": i, "name": "State=" + st} for st, i in new.items()], []
    for st, vid in new.items():
        v = nodes[vid]
        cbg = own_bg(nodes, vid, args.bg)
        lay = v.get("layout") or {}
        if st == "Pressed" and pressed_offset:
            off = pressed_offset
            if lay.get("mode") in ("horizontal", "vertical", "grid"):
                t, r, b, l = lay.get("padding") or [0, 0, 0, 0]
                if b < off:
                    no_change.append({"id": vid, "why": "paddingBottom %g < pressed offset %g" % (b, off)})
                else:
                    edit.append({"command": "node.set", "params": {"ids": [vid], "paddingTop": t + off, "paddingBottom": b - off}})
                    if cbg is not None and parent_of(nodes, cbg) == vid and not nodes[cbg].get("absolute"):
                        no_change.append({"id": vid, "why": "%s is in the auto-layout flow and moves with the content" % args.bg})
            else:
                for k in v.get("kids", []):
                    if k != cbg:
                        edit.append({"command": "node.set", "params": {"ids": [k], "y": nodes[k]["y"] + off}})
        if st not in tokens:
            no_change.append({"id": vid, "why": "no %s token given" % st.lower()})
        elif cbg is not None and bg_art:
            no_change.append({"id": vid, "why": "%s is image art; overlay by hand" % args.bg})
        elif cbg is not None:
            par = parent_of(nodes, cbg)
            b = nodes[cbg]
            props = {"fill": "#000000", "constraints": {"horizontal": "leftRight", "vertical": "topBottom"},
                     "cornerRadius": b.get("cornerRadius") or 0}
            if (nodes[par].get("layout") or {}).get("mode") in ("horizontal", "vertical", "grid"):
                props["absolute"] = True
            tag = "ov_" + st
            edit.append({"command": "node.create", "as": tag, "params": {
                "type": "rectangle", "name": "Overlay", "parent": par, "index": nodes[par]["kids"].index(cbg) + 1,
                "x": b["x"], "y": b["y"], "width": b["width"], "height": b["height"], "props": props}})
            edit.append({"command": "variable.bind", "params": {"ids": [{"$ref": tag}], "field": "fill", "variable": tokens[st]}})
            rv = (b.get("boundVariables") or {}).get("cornerRadius")
            if rv:
                edit.append({"command": "variable.bind", "params": {"ids": [{"$ref": tag}], "field": "cornerRadius", "variable": rv}})
    order = ["Default"] + states
    vs = fc.variants(nodes, set_id)
    w = max(nodes[i]["width"] for i in vs)
    h = max(nodes[i]["height"] for i in vs)
    positions = []
    for i in vs:
        x = PAD + order.index(nodes[i]["name"].split("=", 1)[1]) * (w + GAP)
        edit.append({"command": "node.set", "params": {"ids": [i], "x": x, "y": PAD}})
        positions.append({"name": nodes[i]["name"], "x": x, "y": PAD})
    edit.append({"command": "node.set", "params": {"ids": [set_id], "x": home[0], "y": home[1],
                                                   "width": 2 * PAD + len(vs) * w + (len(vs) - 1) * GAP,
                                                   "height": 2 * PAD + h, "clip": False}})
    out = fc.run(edit, f, save=True)
    for c, r in zip(edit, out):
        if c.get("as", "").startswith("ov_"):
            added.append({"id": r["id"], "name": "State=%s / Overlay" % c["as"][3:]})
    fc.dump({"set": {"id": set_id, "name": base_name}, "exposed": exposed, "added": added,
             "variantCount": len(vs), "axes": {"State": order}, "noVisualChange": no_change, "positions": positions})


if __name__ == "__main__":
    main()
