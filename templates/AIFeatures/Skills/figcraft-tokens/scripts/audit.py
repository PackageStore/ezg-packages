#!/usr/bin/env python3
"""Read-only token audits of one component set in a .figcraft file.

  audit.py tokens --file F --set ID [--scale 4,8,12]   unbound fills/strokes/blur/radius/padding/gap, unstyled text, spacingHistogram
  audit.py naming --file F --set ID                    generic (hygiene S-2) and spaced layer names
  audit.py states --file F --set ID                    missing State values for the set's archetype
  audit.py inventory --file F                          every component set and standalone component, by page
  audit.py variables --file F                          variables with all scopes, empty scopes, alias values or bad names
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fc_read as fc  # noqa: E402

PAINT = {"FRAME", "COMPONENT", "COMPONENT_SET", "INSTANCE", "RECTANGLE", "ELLIPSE", "POLYGON",
         "STAR", "VECTOR", "BOOLEAN_OPERATION", "TEXT", "LINE"}
RADIUS = {"FRAME", "COMPONENT", "INSTANCE", "RECTANGLE"}
LAYOUT = {"FRAME", "COMPONENT", "INSTANCE"}
GENERIC = re.compile(r"^(Frame|Group|Rectangle|Ellipse|Vector|Line|Text|Instance|Component|Polygon|Star|"
                     r"Boolean|Union|Subtract|Intersect|Exclude|Slice|Image)(\s+\d+)?$")

# Expected states per archetype (longest name match wins). The values are the game ladder:
# Default/Pressed/Hover, Empty/Filled, Off/On. No web states (Disabled, Active, Focused).
STATE_MAP = {
    "btn plate": ["Default"], "bg btn": ["Default"], "icon button": ["Default", "Pressed", "Hover"],
    "menu button": ["Default", "Pressed", "Hover"], "resource bar": ["Default"], "stat container": ["Default"],
    "text template": ["Default"],
    "btn": ["Default", "Pressed", "Hover"], "button": ["Default", "Pressed", "Hover"], "row": ["Default"],
    "card": ["Default"], "boost": ["Default"], "slot": ["Empty", "Filled"], "toggle": ["Off", "On"],
    "tab": ["Default", "Pressed", "Hover"], "plate": ["Default"], "popup": ["Default"], "progress": ["Default"],
    "bar": ["Default"], "timer": ["Default"], "rarity": ["Default"], "currency": ["Default"],
    "holder": ["Default"], "icon": ["Default"], "frame": ["Default"], "container": ["Default"], "text": ["Default"],
}
NO_STATE = {"plate", "bg btn", "btn plate", "row", "card", "boost", "popup", "progress", "bar", "timer", "rarity",
            "currency", "resource bar", "holder", "text", "text template", "stat container", "icon", "frame",
            "container", "divider", "image", "logo"}


def load_set(path, set_id):
    nodes = fc.tree(path, [set_id])
    if nodes[set_id].get("type") not in ("COMPONENT_SET", "COMPONENT"):
        raise SystemExit("audit: %s is %s, not a component set" % (set_id, nodes[set_id].get("type")))
    return nodes


def axes_of(nodes, set_id):
    axes = {}
    for v in fc.variants(nodes, set_id):
        for pair in nodes[v]["name"].split(","):
            k, _, val = pair.partition("=")
            if val:
                axes.setdefault(k.strip(), [])
                if val.strip() not in axes[k.strip()]:
                    axes[k.strip()].append(val.strip())
    return axes


def audit_tokens(path, set_id, scale):
    nodes = load_set(path, set_id)
    errors, warnings, hist, checked = [], [], {}, 0
    seen = set()

    def add(lst, ctx, prop, value, issue):
        key = (ctx["node"], prop, value, issue)
        if key not in seen:
            seen.add(key)
            lst.append(dict(ctx, property=prop, value=value, issue=issue))

    for v in fc.variants(nodes, set_id):
        for i in [v] + fc.descendants(nodes, v):
            n = nodes[i]
            t, bv = n.get("type"), n.get("boundVariables") or {}
            ctx = {"variant": nodes[v]["name"], "node": n.get("name"), "nodeId": i}
            if t in PAINT:
                for kind in ("fill", "stroke"):
                    for k, p in enumerate(n.get(kind + "s") or []):
                        if p.get("type") != "solid" or p.get("visible") is False:
                            continue
                        checked += 1
                        if not fc.is_bound(bv, kind, k):
                            add(errors, ctx, "%ss[%d]" % (kind, k), p.get("color"), "unbound " + kind)
                for k, e in enumerate(n.get("effects") or []):
                    if e.get("visible") is False or e.get("type") not in ("layerBlur", "backgroundBlur"):
                        continue
                    checked += 1
                    if not any(key.startswith("effects/%d/" % k) for key in bv):
                        add(warnings, ctx, "effects[%d]" % k, e.get("radius"), "unbound blur radius")
            lay = n.get("layout") or {}
            if t in LAYOUT and lay.get("mode") in ("horizontal", "vertical", "grid"):
                pad = lay.get("padding") or [0, 0, 0, 0]
                props = [(side, pad[fc.PAD_SIDES[side][1]], fc.pad_bound(bv, side)) for side in fc.PAD_SIDES]
                props.append(("gap", lay.get("gap") or 0, "gap" in bv))
                for prop, val, bound in props:
                    if not val or val <= 0:
                        continue
                    checked += 1
                    if bound:
                        continue
                    hist[val] = hist.get(val, 0) + 1
                    if not scale:
                        add(warnings, ctx, prop, "%gpx" % val, "unbound %s (no spacing scale defined yet)" % prop)
                    elif val in scale:
                        add(errors, ctx, prop, "%gpx" % val, "unbound %s on the spacing scale" % prop)
                    else:
                        add(warnings, ctx, prop, "%gpx" % val, "unbound %s off the spacing scale" % prop)
            r = n.get("cornerRadius")
            if t in RADIUS and isinstance(r, (int, float)) and r > 0:
                checked += 1
                if "cornerRadius" not in bv and "topLeftRadius" not in bv:
                    add(errors, ctx, "cornerRadius", "%gpx" % r, "unbound cornerRadius")
            if t == "TEXT":
                checked += 1
                if not (n.get("styles") or {}).get("text"):
                    add(errors, ctx, "textStyle", n.get("characters", "")[:20], "missing text style")
    return {"componentName": nodes[set_id]["name"], "componentId": set_id, "errors": errors,
            "warnings": warnings, "spacingHistogram": dict(sorted(hist.items())),
            "summary": {"errorCount": len(errors), "warningCount": len(warnings), "totalChecked": checked}}


def audit_naming(path, set_id):
    nodes = load_set(path, set_id)
    generic, spaced, names = [], [], set()
    for v in fc.variants(nodes, set_id):
        for i in fc.descendants(nodes, v, stop_at_instance=True):
            n = nodes[i]
            if n["name"] in names:
                continue
            names.add(n["name"])
            if GENERIC.match(n["name"]):
                generic.append({"name": n["name"], "type": n.get("type"), "nodeId": i})
            elif re.search(r"\s", n["name"]):
                spaced.append({"name": n["name"], "type": n.get("type"), "nodeId": i})
    total = len(names)
    return {"componentName": nodes[set_id]["name"], "componentId": set_id, "total": total,
            "semantic": total - len(generic), "percentage": round(100 * (total - len(generic)) / total, 1) if total else 100,
            "genericNames": generic, "spacedNames": spaced}


def audit_states(path, set_id):
    nodes = load_set(path, set_id)
    norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
    matches = sorted((k for k in STATE_MAP if norm(k) in norm(nodes[set_id]["name"])), key=len, reverse=True)
    kind = matches[0] if matches else "unknown"
    axes = axes_of(nodes, set_id)
    out = {"componentName": nodes[set_id]["name"], "componentId": set_id, "componentType": kind,
           "allVariantProperties": axes}
    if kind in NO_STATE:
        return dict(out, stateProperty=None, expectedStates=[], foundStates=[], missingStates=[], percentage=100,
                    note="Archetype does not require interactive states — score N/A.")
    expected = STATE_MAP.get(kind, ["Default"])
    key = next((k for k in axes if k.lower() in ("state", "states", "status", "condition")), None)
    found = axes[key] if key else ["Default"]
    missing = [s for s in expected if s.lower() not in {f.lower() for f in found}]
    return dict(out, stateProperty=key, expectedStates=expected, foundStates=found, missingStates=missing,
                percentage=round(100 * (len(expected) - len(missing)) / len(expected), 1))


def inventory(path):
    comps = fc.run([{"command": "component.list", "params": {}}], path)[0]
    pages = {p["id"]: p["name"] for p in fc.info(path)["pages"]}
    sets = [c for c in comps if c["type"] == "COMPONENT_SET"]
    set_names = {c["name"] for c in sets}
    standalone = [c for c in comps if c["type"] == "COMPONENT" and not (len(c.get("folder", [])) > 1 and c["folder"][-1] in set_names)]
    rows = []
    for c in sets + standalone:
        n = sum(1 for v in comps if v["type"] == "COMPONENT" and c["type"] == "COMPONENT_SET"
                and v.get("folder", [])[-1:] == [c["name"]] and v.get("page") == c.get("page"))
        rows.append({"id": c["id"], "name": c["name"], "type": c["type"], "page": pages.get(c.get("page")),
                     "variants": n or 1, "instances": c.get("instances"), "library": c.get("library")})
    return {"count": len(rows), "components": rows}


def audit_variables(path):
    data = fc.run([{"command": "variable.list", "params": {}}], path)[0]
    cols = {c["id"]: c["name"] for c in data["collections"]}
    out = {"allScopes": [], "emptyScopes": [], "aliases": [], "badNames": []}
    for v in data["variables"]:
        row = {"id": v["id"], "name": v["name"], "collection": cols.get(v["collection"])}
        if "scopes" not in v:  # variable.list leaves `scopes` out when the variable has every scope
            out["allScopes"].append(row)
        elif not v["scopes"]:
            out["emptyScopes"].append(row)
        if any("alias" in val or val.get("type") == "alias" for val in v["values"].values()):
            out["aliases"].append(row)
        if not re.match(r"^[a-z0-9-]+(/[a-z0-9-]+)+$", v["name"]):
            out["badNames"].append(row)
    out["count"] = len(data["variables"])
    return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("mode", choices=["tokens", "naming", "states", "inventory", "variables"])
    a.add_argument("--file", required=True)
    a.add_argument("--set", type=int)
    a.add_argument("--scale", default="", help="spacing scale, comma separated; empty = discovery mode")
    args = a.parse_args()
    if args.mode in ("inventory", "variables"):
        return fc.dump(inventory(args.file) if args.mode == "inventory" else audit_variables(args.file))
    if args.set is None:
        raise SystemExit("audit: --set is required")
    if args.mode == "tokens":
        scale = [float(s) for s in args.scale.split(",") if s.strip()]
        return fc.dump(audit_tokens(args.file, args.set, scale))
    fc.dump(audit_naming(args.file, args.set) if args.mode == "naming" else audit_states(args.file, args.set))


if __name__ == "__main__":
    main()
