#!/usr/bin/env python3
"""Lay out a diagram spec and print FigCraft batch steps.

Usage:
  python3 diagram.py spec.json            > steps.json   # steps for `batch {commands}` (no file step)
  python3 diagram.py spec.json --new-board > script.json # same, opened by file.newBoard, for `figcraft-cli run`

Spec kinds: flow (flowchart, state, architecture, ERD), sequence, gantt. See SKILL.md.
"""
import json
import sys
from datetime import date, timedelta

GAP_MAIN = 140
GAP_CROSS = 60
BAND_GAP = 80
PAD = 48
TITLE_H = 100
SIZE = {"diamond": (180, 140), "ellipse": (120, 120)}
DEFAULT_SIZE = (200, 100)
LINES = {"dashed": {"dashes": [10, 8]}, "dotted": {"dashes": [2, 6]}, "thick": {"strokeWeight": 4}}


def step(command, params, name=None):
    s = {"command": command, "params": params}
    if name:
        s["as"] = name
    return s


def ref(name):
    return {"$ref": name}


def title_step(spec, x, y):
    if not spec.get("title"):
        return []
    return [step("text.create", {"text": spec["title"], "x": x, "y": y,
                                 "props": {"fontSize": 48, "fontStyle": "Bold"}})]


def node_size(n):
    if "rows" in n:
        return 160 * max(len(r) for r in [[n.get("text", n["id"])]] + n["rows"]), 40 * (len(n["rows"]) + 1) + 2
    if "w" in n and "h" in n:
        return n["w"], n["h"]
    return SIZE.get(n.get("shape", "rectangle"), DEFAULT_SIZE)


def layers_of(nodes, edges):
    ids = [n["id"] for n in nodes]
    out = {i: [] for i in ids}
    for e in edges:
        out[e["from"]].append(e["to"])
    back, state = set(), {}

    def dfs(u):
        state[u] = 1
        for v in out[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    for i in ids:
        if i not in state:
            dfs(i)
    preds = {i: [] for i in ids}
    for e in edges:
        a, b = e["from"], e["to"]
        if (a, b) in back:
            a, b = b, a
        if a != b:
            preds[b].append(a)
    layer = {}

    def depth(u, seen=()):
        if u in layer:
            return layer[u]
        layer[u] = 0 if not preds[u] else 1 + max(depth(p) for p in preds[u])
        return layer[u]

    for i in ids:
        depth(i)
    for n in nodes:
        if "layer" in n:
            layer[n["id"]] = n["layer"]
    return layer, preds, back


def flow(spec):
    horiz = spec.get("direction", "LR").upper() == "LR"
    nodes, edges = spec["nodes"], spec.get("edges", [])
    groups = spec.get("groups", [])
    by_id = {n["id"]: n for n in nodes}
    layer, preds, back = layers_of(nodes, edges)
    band_ids = [g["id"] for g in groups] + [None]
    nlayers = max(layer.values()) + 1

    # Order inside each (band, layer) cell: first appearance, then barycentre of predecessors.
    cells = {}
    for n in nodes:
        cells.setdefault((n.get("group"), layer[n["id"]]), []).append(n["id"])
    pos = {}
    for (_, _), members in cells.items():
        for k, m in enumerate(members):
            pos[m] = k
    for _ in range(2):
        for key in sorted(cells, key=lambda k: k[1]):
            members = cells[key]
            members.sort(key=lambda m: (sum(pos[p] for p in preds[m]) / len(preds[m])) if preds[m] else pos[m])
            for k, m in enumerate(members):
                pos[m] = k

    size = {n["id"]: node_size(n) for n in nodes}
    main_len = [0] * nlayers  # thickness of each layer along the flow
    for n in nodes:
        w, h = size[n["id"]]
        main_len[layer[n["id"]]] = max(main_len[layer[n["id"]]], w if horiz else h)
    main_at = [0] * nlayers
    for i in range(1, nlayers):
        main_at[i] = main_at[i - 1] + main_len[i - 1] + GAP_MAIN

    top = TITLE_H if spec.get("title") else 0
    cross = top
    place, sections, steps = {}, [], []
    for b in band_ids:
        members = [n for n in nodes if n.get("group") == b]
        if not members:
            continue
        band_start = cross + (PAD + 40 if b else 0)
        def stack(li):
            ms = cells.get((b, li), [])
            return sum(size[m][1] if horiz else size[m][0] for m in ms) + GAP_CROSS * max(0, len(ms) - 1)

        thick = max(stack(li) for li in range(nlayers))
        for li in range(nlayers):
            c = band_start + (thick - stack(li)) / 2  # centre each layer's stack in the band
            for m in cells.get((b, li), []):
                w, h = size[m]
                along = main_at[li] + (main_len[li] - (w if horiz else h)) / 2 + (PAD if b else 0)
                place[m] = (along, c) if horiz else (c, along + top)
                c += (h if horiz else w) + GAP_CROSS
        if b:
            xs = [place[n["id"]][0] for n in members] + [place[n["id"]][0] + size[n["id"]][0] for n in members]
            ys = [place[n["id"]][1] for n in members] + [place[n["id"]][1] + size[n["id"]][1] for n in members]
            g = next(g for g in groups if g["id"] == b)
            sx, sy = min(xs) - PAD, min(ys) - PAD - 40
            sections.append((b, g, sx, sy, max(xs) + PAD - sx, max(ys) + PAD - sy))
        cross = band_start + thick + (PAD if b else 0) + BAND_GAP

    steps += title_step(spec, 0, 0)
    for b, g, sx, sy, sw, sh in sections:
        steps.append(step("node.create", {"type": "section", "x": sx, "y": sy, "width": sw, "height": sh,
                                          "name": g.get("label", b)}, "sec_" + b))
        if g.get("color"):
            steps.append(step("node.set", {"ids": [ref("sec_" + b)], "props": {"fill": g["color"]}}))
    origin = {b: (sx, sy) for b, _, sx, sy, _, _ in sections}
    for n in nodes:
        x, y = place[n["id"]]
        parent = {}
        if n.get("group") and "rows" not in n:  # board.table takes no parent: tables stay on the page
            ox, oy = origin[n["group"]]
            x, y = x - ox, y - oy
            parent = {"parent": ref("sec_" + n["group"])}
        w, h = size[n["id"]]
        if "rows" in n:
            steps.append(step("board.table", {"cells": [[n.get("text", n["id"])] + [""] * (len(n["rows"][0]) - 1)] + n["rows"],
                                              "x": x, "y": y}, "n_" + n["id"]))
        else:
            p = {"shape": n.get("shape", "rectangle"), "x": x, "y": y, "width": w, "height": h,
                 "text": n.get("text", n["id"]), "color": n.get("color", spec.get("color", "gray"))}
            p.update(parent)
            steps.append(step("board.shape", p, "n_" + n["id"]))
    for k, e in enumerate(edges):
        p = {"from": ref("n_" + e["from"]), "to": ref("n_" + e["to"]), "style": e.get("style", spec.get("edgeStyle", "elbow"))}
        if (e["from"], e["to"]) in back:  # loop back around the row, not through it
            side = "top" if horiz else "left"
            p.update({"style": "elbow", "fromSide": side, "toSide": side})
        for key in ("label", "startCap", "endCap", "fromSide", "toSide"):
            if key in e:
                p[key] = e[key]
        steps.append(step("board.connector", p, "e%d" % k))
        if e.get("line") in LINES:
            steps.append(step("node.set", {"ids": [ref("e%d" % k)], "props": LINES[e["line"]]}))
    return steps


def sequence(spec):
    parts, msgs = spec["participants"], spec["messages"]
    top = TITLE_H if spec.get("title") else 0
    col = {p["id"]: 120 + i * 280 for i, p in enumerate(parts)}
    head_h, row = 80, 70
    end_y = top + head_h + 60 + row * len(msgs) + 40
    steps = title_step(spec, 0, 0)
    for p in parts:
        cx = col[p["id"]]
        steps.append(step("board.shape", {"shape": p.get("shape", "rectangle"), "x": cx - 100, "y": top, "width": 200,
                                          "height": head_h, "text": p.get("text", p["id"]),
                                          "color": p.get("color", spec.get("color", "blue"))}))
        steps.append(step("vector.create", {"points": [[0, 0], [0, end_y - top - head_h]], "x": cx, "y": top + head_h,
                                            "name": "Lifeline " + p.get("text", p["id"]),
                                            "props": {"stroke": "#8A8A8A", "strokeWeight": 2, "dashes": [6, 6]}}))
    y = top + head_h + 60
    for k, m in enumerate(msgs):
        a, b = col[m["from"]], col[m["to"]]
        if a == b:  # a self call: an open loop to the right with an arrow end
            steps.append(step("vector.create", {"points": [[0, 0], [60, 0], [60, 36], [0, 36]], "closed": False, "x": a, "y": y,
                                                "name": "Self " + m.get("text", ""),
                                                "props": {"stroke": "#1E1E1E", "strokeWeight": 2, "fill": "none", "endCap": "lineArrow"}}))
            if m.get("text"):
                steps.append(step("text.create", {"text": m["text"], "x": a + 72, "y": y + 6, "props": {"fontSize": 14}}))
            y += row + 36
            continue
        else:
            p = {"from": {"x": a, "y": y}, "to": {"x": b, "y": y}, "style": "straight"}
        if m.get("text"):
            p["label"] = m["text"]
        steps.append(step("board.connector", p, "m%d" % k))
        line = m.get("line", "dashed" if m.get("reply") else None)
        if line in LINES:
            steps.append(step("node.set", {"ids": [ref("m%d" % k)], "props": LINES[line]}))
        y += row
    return steps


def gantt(spec):
    unit = spec.get("pxPerDay", 40)
    start = date.fromisoformat(spec["start"])
    top = TITLE_H if spec.get("title") else 0
    label_w, bar_h, gap = 240, 48, 16
    steps = title_step(spec, 0, 0)
    last = start
    for s in spec["sections"]:
        for t in s["tasks"]:
            last = max(last, date.fromisoformat(t.get("end", t["start"])))
    days = (last - start).days + 1
    every = max(1, spec.get("tickDays", 7 if days > 28 else 1))
    for d in range(0, days + 1, every):
        steps.append(step("text.create", {"text": (start + timedelta(days=d)).strftime("%d/%m"), "x": label_w + d * unit,
                                          "y": top, "props": {"fontSize": 16}}))
    y = top + 40
    for s in spec["sections"]:
        steps.append(step("text.create", {"text": s["label"], "x": 0, "y": y, "props": {"fontSize": 24, "fontStyle": "Bold"}}))
        y += 44
        for t in s["tasks"]:
            d0 = (date.fromisoformat(t["start"]) - start).days
            x = label_w + d0 * unit
            if t.get("milestone"):
                steps.append(step("board.shape", {"shape": "diamond", "x": x - 20, "y": y + 4, "width": 40, "height": 40,
                                                  "color": t.get("color", "red")}))
                steps.append(step("text.create", {"text": t["text"], "x": x + 28, "y": y + 12, "props": {"fontSize": 16}}))
            else:
                d1 = (date.fromisoformat(t["end"]) - start).days + 1
                steps.append(step("board.shape", {"shape": "roundedRectangle", "x": x, "y": y, "width": max(unit, (d1 - d0) * unit),
                                                  "height": bar_h, "text": t["text"], "color": t.get("color", s.get("color", "blue"))}))
            y += bar_h + gap
        y += gap * 2
    return steps


def main():
    spec = json.load(open(sys.argv[1]))
    kind = spec.get("kind", "flow")
    steps = {"flow": flow, "sequence": sequence, "gantt": gantt}[kind](spec)
    if "--new-board" in sys.argv:
        steps.insert(0, step("file.newBoard", {"name": spec.get("title", "Diagram")}))
    json.dump(steps, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
