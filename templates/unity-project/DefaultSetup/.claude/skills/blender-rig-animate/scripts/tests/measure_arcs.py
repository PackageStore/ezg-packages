"""Measure the path of a held weapon with the metric of check_anim's ARC_KINK gate (rigkit/arcs.py), to calibrate it on
clips the team judged. Read-only: nothing is saved.

  blender -b --factory-startup --python tests/measure_arcs.py -- fbx2h <folder> <weapon.fbx> [name filter]
  blender -b anim.blend --factory-startup --python tests/measure_arcs.py -- blend [action,action..]

fbx2h: clips of a pack whose skeleton is empties (3ds Max biped, e.g. ExplosiveLLC) and whose two-hand weapon is not in
the clip files: the blade is rebuilt from the two hands on its handle. The handle axis is where the left hand sits in
the frame of the right hand (averaged over the clip: the grip is rigid), the blade points the other way, the tip is at
0.75 x the weapon's length (its mesh, `weapon.fbx`) from the right hand. Height = the highest head position + 12 %.
blend: every hand-held prop of the rig (rig spec "props", else every Prop_ bone with a rigid mesh), its tip = the
vertex farthest from the grip (as the gate); height as check_anim.
Numbers found on 2026-09-30: see reference/failure-catalog.md, section F.
"""
import glob
import json
import os
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from rigkit import arcs as ARC  # noqa: E402
from rigkit import common as C  # noqa: E402

TIP_SHARE = 0.75


def report(name, pts, height):
    kinks, sharpest = ARC.path_kinks(pts, ARC.MOVING * height)
    worst = max(kinks, key=lambda k: k[1]) if kinks else None
    print("ARCS %-44s kinks %2d  sharpest %5.1f deg%s" % (
        name, len(kinks), sharpest, ("  worst %.0f on f%.2f" % (worst[1], worst[0])) if worst else ""))
    return len(kinks), sharpest


def clear():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)


def fbx2h(folder, weapon, filt):
    clear()
    bpy.ops.import_scene.fbx(filepath=weapon)
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    length = max(max(o.dimensions) for o in obs) if obs else 1.2
    print("ARCS weapon %s: %.2f m, tip at %.2f m from the right hand" % (os.path.basename(weapon), length,
                                                                      TIP_SHARE * length))
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.FBX")) + glob.glob(os.path.join(folder, "*.fbx"))):
        name = os.path.basename(path)
        if filt and filt not in name:
            continue
        clear()
        bpy.ops.import_scene.fbx(filepath=path)
        rh = next((o for o in bpy.data.objects if o.name.endswith("R_Hand")), None)
        lh = next((o for o in bpy.data.objects if o.name.endswith("L_Hand")), None)
        head = next((o for o in bpy.data.objects if o.name.endswith("Head")), None)
        if rh is None or lh is None:
            continue
        f0, f1 = (int(x) for x in bpy.data.actions[0].frame_range)
        sc = bpy.context.scene
        rel, top = Vector(), 0.0
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            M = rh.matrix_world
            rel += (M.inverted() @ lh.matrix_world.translation).normalized()
            if head is not None:
                top = max(top, head.matrix_world.translation.z)
        blade = -(rel / (f1 - f0 + 1)).normalized()
        spread = 0.0
        pts = []
        for f in range(f0, f1):
            for s in range(ARC.SUBSTEPS):
                sc.frame_set(f, subframe=s / float(ARC.SUBSTEPS))
                M = rh.matrix_world
                pts.append(M @ (blade * (TIP_SHARE * length / M.to_scale().length * 3 ** 0.5)))
        for f in range(f0, f1 + 1, 4):
            sc.frame_set(f)
            d = (rh.matrix_world.inverted() @ lh.matrix_world.translation).normalized()
            spread = max(spread, (-d).angle(blade))
        height = (top or 1.6) * 1.12
        k, sh = report("%s (grip spread %.0f deg)" % (name, spread * 57.2958), pts, height)
        rows.append((name, k, sh))
    return rows


def blend(names):
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    raw = arm.get("rk_spec")
    held = None
    try:
        held = {p.get("bone") for p in json.loads(raw).get("props", [])} if raw else None
    except (TypeError, ValueError):
        held = None
    bones = {}
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not any(m.type == "ARMATURE" and m.object == arm for m in ob.modifiers):
            continue
        W, groups = C.read_weights(ob)
        if not len(groups) or W.shape[0] == 0:
            continue
        j = int(W.sum(0).argmax())
        if W[:, j].min() < 0.99:
            continue   # soft skin
        b = groups[j]
        if (held is not None and b in held) or (held is None and b.startswith("Prop_")):
            bones.setdefault(b, []).append(ob)
    height = float(bpy.context.scene.get("rk_height") or 0.0) or 1.46
    acts = [bpy.data.actions[n] for n in names] if names else [a for a in bpy.data.actions if a.get("rk_clip")]
    rows = []
    for act in acts:
        C.assign_action(arm, act)
        f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
        for b, obs in sorted(bones.items()):
            tip = ARC.prop_tip(arm, b, obs)
            if tip is None:
                continue
            pts = ARC.sample_tip(arm, b, tip, f0, f1)
            k, sh = report("%s / %s" % (act.name, b), pts, height)
            rows.append((act.name, b, k, sh))
    return rows


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not a:
        print(__doc__)
        return
    if a[0] == "fbx2h":
        fbx2h(a[1], a[2], a[3] if len(a) > 3 else "")
    elif a[0] == "blend":
        blend([n for n in (a[1].split(",") if len(a) > 1 else []) if n])


main()
