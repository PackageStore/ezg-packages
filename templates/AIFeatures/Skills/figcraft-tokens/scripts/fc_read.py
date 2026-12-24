"""Read and write a .figcraft file on disk through `figcraft-cli run`. Standard library only.

Shared by the figcraft-tokens and figcraft-components scripts. Reads never save:
`run(steps, path)` without `save=True` opens the file, runs the steps and drops the session.
"""
import json
import os
import subprocess
import tempfile

CLI = os.environ.get("FIGCRAFT_CLI", os.path.expanduser("~/.local/bin/figcraft-cli"))
FIELDS = ["name", "type", "x", "y", "width", "height", "visible", "fills", "strokes", "effects",
          "cornerRadius", "boundVariables", "layout", "styles", "characters", "mainComponent",
          "componentPropertyDefinitions", "componentProperties", "description", "clip", "absolute"]


class FigcraftError(RuntimeError):
    pass


def run(steps, path=None, save=False, timeout=180):
    """Run command steps ({command, params, as?}) as one undo step; returns the step results."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(steps, f)
        script = f.name
    cmd = [CLI, "run", script]
    if path and (os.path.exists(path) or not save):  # saving to a missing path starts a new document
        cmd += ["--in", str(path)]
    if save:
        cmd += ["--out", str(path)]
        if path and os.path.exists(path):
            cmd.append("--in-place")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    finally:
        os.unlink(script)
    lines = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
    bad = [l for l in lines if not l.get("ok")]
    if p.returncode != 0 or bad:
        raise FigcraftError(bad[0].get("error") if bad else p.stderr.strip())
    return [l.get("result") for l in lines]


def info(path):
    p = subprocess.run([CLI, "info", "--json", str(path)], capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        raise FigcraftError(p.stderr.strip())
    return json.loads(p.stdout)


def page_id(path, name):
    for p in info(path)["pages"]:
        if p["name"] == name:
            return p["id"]
    raise FigcraftError("page not found: " + name)


def tree(path, roots, fields=FIELDS):
    """Every node under `roots` (ids), as {id: node}; node["kids"] lists child ids, node["parent"] its parent."""
    nodes, frontier = {}, list(roots)
    while frontier:
        res = run([{"command": "node.get", "params": {"id": i, "fields": fields}} for i in frontier], path)
        nxt = []
        for r in res:
            if r is None:
                continue
            kids = r.pop("children", None) or []
            r["kids"] = [k["id"] for k in kids]
            nodes.setdefault(r["id"], {}).update(r)
            for k in kids:
                k.pop("children", None)
                k["parent"] = r["id"]
                nodes.setdefault(k["id"], {}).update(k)
                if k.get("childCount"):
                    nxt.append(k["id"])
        frontier = nxt
    return nodes


def descendants(nodes, root, stop_at_instance=False):
    """Ids under root in tree order; with stop_at_instance, an instance's own children are left out."""
    out, stack = [], list(reversed(nodes[root].get("kids", [])))
    while stack:
        i = stack.pop()
        out.append(i)
        if stop_at_instance and nodes[i].get("type") == "INSTANCE":
            continue
        stack.extend(reversed(nodes[i].get("kids", [])))
    return out


def in_instance(nodes, i):
    p = nodes[i].get("parent")
    while p is not None and p in nodes:
        if nodes[p].get("type") == "INSTANCE":
            return True
        p = nodes[p].get("parent")
    return False


def variants(nodes, set_id):
    n = nodes[set_id]
    return list(n.get("kids", [])) if n.get("type") == "COMPONENT_SET" else [set_id]


def is_bound(bv, kind, i):
    """kind: fill or stroke. Index 0 also binds as the bare key."""
    return f"{kind}s/{i}/color" in bv or f"{kind}s/{i}" in bv or (i == 0 and kind in bv)


PAD_SIDES = {"paddingTop": ("paddingVertical", 0), "paddingRight": ("paddingHorizontal", 1),
             "paddingBottom": ("paddingVertical", 2), "paddingLeft": ("paddingHorizontal", 3)}


def pad_bound(bv, side):
    return side in bv or PAD_SIDES[side][0] in bv or "padding" in bv


def hex_rgb(h):
    s = h.lstrip("#")
    return tuple(int(s[k:k + 2], 16) for k in (0, 2, 4))


def var_rgb(v):
    return tuple(round(v[c] * 255) for c in ("r", "g", "b"))


def dump(obj):
    print(json.dumps(obj, indent=1, ensure_ascii=False))


def page_kids(path, pid):
    r = run([{"command": "node.get", "params": {"id": pid, "fields": ["name", "type", "x", "y", "width", "height"]}}], path)[0]
    return r.get("children") or []


def s10_home(kids, exclude=()):
    """figcraft-hygiene S-10: the end of the page's last row, 100 px right of its rightmost node."""
    others = [k for k in kids if k["id"] not in exclude]
    if not others:
        return 0, 0
    last = max(k["y"] for k in others)
    row = [k for k in others if k["y"] + k["height"] >= last]
    return max(k["x"] + k["width"] for k in row) + 100, min(k["y"] for k in row)


def page_of(path, ids):
    """{id: page name} for the given ids (top-level or nested)."""
    pages = info(path)["pages"]
    found = run([{"command": "node.find", "params": {"root": p["id"], "limit": 10000}} for p in pages], path)
    out = {}
    for p, f in zip(pages, found):
        hit = set(f["ids"]) | {k["id"] for k in page_kids(path, p["id"])}
        for i in ids:
            if i in hit:
                out[i] = p["name"]
    return out


def descriptions(path):
    """{id: description} for every node that has one. node.get / get_node do not report a COMPONENT_SET's
    description (0.18.1), so this reads it from `figcraft-cli convert <file> <tmp>.json` (FigCraft JSON)."""
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "doc.json")
        p = subprocess.run([CLI, "convert", str(path), out], capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            raise FigcraftError(p.stderr.strip())
        with open(out, encoding="utf-8") as f:
            nodes = json.load(f).get("nodes") or {}
    return {int(k): v["description"] for k, v in nodes.items() if isinstance(v, dict) and v.get("description")}
