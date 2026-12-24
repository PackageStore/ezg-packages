#!/usr/bin/env python3
"""Project posed 3D faces to flat FigCraft vector quads (FigCraft has no 3D transforms).

Usage: python3 project.py scene.json > steps.json   # steps for `batch {commands}` or `figcraft-cli run`

scene.json:
{
  "center": [400, 300],            # page point the scene is built around (also the vanishing point)
  "perspective": 800,              # camera distance in px; -1 (or omitted) = orthographic / isometric
  "camera": "rotateX(-30) rotateY(45)",   # optional CSS-style transform applied to the whole scene
  "parent": 12,                    # optional frame id; points are then relative to that frame
  "group": "Cube",                 # optional: wrap the faces in a group of this name
  "faces": [
    {"name": "Front", "w": 200, "h": 200, "x": 0, "y": 0,
     "transform": "translateZ(100)", "fill": "#E8A33D", "backface": false}
  ]
}

Each face is a w x h rectangle centred on (x, y) relative to "center", posed by a CSS-style transform
string (rotateX/rotateY/rotateZ in degrees, translateX/translateY/translateZ in px, scale). Like CSS,
the functions are listed outermost first, and the point is transformed by the rightmost one first.
Faces are emitted back to front (painter's order). A face turned away from the viewer is skipped
unless "backface" is true.
"""
import json
import math
import re
import sys


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def ident():
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def op_matrix(name, v):
    m = ident()
    if name in ("rotateX", "rotateY", "rotateZ"):
        c, s = math.cos(math.radians(v)), math.sin(math.radians(v))
        if name == "rotateX":
            m[1][1], m[1][2], m[2][1], m[2][2] = c, -s, s, c
        elif name == "rotateY":
            m[0][0], m[0][2], m[2][0], m[2][2] = c, s, -s, c
        else:
            m[0][0], m[0][1], m[1][0], m[1][1] = c, -s, s, c
    elif name.startswith("translate"):
        m["XYZ".index(name[-1])][3] = v
    elif name == "scale":
        m[0][0] = m[1][1] = m[2][2] = v
    else:
        raise SystemExit("unknown transform function: " + name)
    return m


def parse(t):
    m = ident()
    for name, v in re.findall(r"(\w+)\(\s*(-?[\d.]+)\w*\s*\)", t or ""):
        m = mat_mul(m, op_matrix(name, float(v)))
    return m


def apply(m, p):
    x, y, z = p
    return tuple(m[i][0] * x + m[i][1] * y + m[i][2] * z + m[i][3] for i in range(3))


def main():
    scene = json.load(open(sys.argv[1]))
    cx, cy = scene["center"]
    d = scene.get("perspective", -1)
    cam = parse(scene.get("camera"))
    faces = []
    for f in scene["faces"]:
        m = mat_mul(cam, mat_mul(parse("translateX(%s) translateY(%s)" % (f.get("x", 0), f.get("y", 0))), parse(f.get("transform"))))
        hw, hh = f["w"] / 2, f["h"] / 2
        pts3 = [apply(m, p) for p in ((-hw, -hh, 0), (hw, -hh, 0), (hw, hh, 0), (-hw, hh, 0))]
        pts2 = []
        for x, y, z in pts3:
            k = d / (d - z) if d and d > 0 else 1.0
            if d and d > 0 and d - z <= 1:
                raise SystemExit("face %s reaches the camera: raise perspective" % f.get("name"))
            pts2.append([round(cx + x * k, 2), round(cy + y * k, 2)])
        # y is down, so a face toward the viewer winds clockwise on screen (positive signed area).
        area = sum(pts2[i][0] * pts2[(i + 1) % 4][1] - pts2[(i + 1) % 4][0] * pts2[i][1] for i in range(4))
        if area <= 0 and not f.get("backface", False):
            continue
        depth = sum(p[2] for p in pts3) / 4
        faces.append((depth, f, pts2))
    faces.sort(key=lambda t: t[0])
    steps = []
    for k, (_, f, pts) in enumerate(faces):
        p = {"points": pts, "closed": True, "x": 0, "y": 0,  # points are absolute: x/y would add to them
             "name": f.get("name", "Face %d" % k), "props": {"fill": f.get("fill", "#D9D9D9")}}
        if f.get("stroke"):
            p["props"].update({"stroke": f["stroke"], "strokeWeight": f.get("strokeWeight", 1)})
        if "parent" in scene:
            p["parent"] = scene["parent"]
        steps.append({"command": "vector.create", "params": p, "as": "f%d" % k})
    if scene.get("group") and steps:
        steps.append({"command": "object.group", "params": {"ids": [{"$ref": "f%d" % k} for k in range(len(steps))],
                                                            "name": scene["group"]}, "as": "group"})
    json.dump(steps, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
