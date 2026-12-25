"""Self-test for arcs (rigkit/arcs.py; Clip(ik="frame"), Clip.arc; pose.py memo).

  blender -b --factory-startup --python-exit-code 1 --python tests/selftest_arcs.py -- [--verbose]

Metric: a circle at constant speed has no kink; a corner at speed is one; a stop and a reversal is none.
Paths: arc_blend starts on p and ends on q, the lift bulges the middle only, the edge stays square to the aim; arc_path
through a control pose starts and ends on its poses and bends towards the control pose.
Bake, on an arm rig built here (no model needed): the prop points where the key asks ("aim_c" in the frame of the
chest) at the keys, with ik="key" and with ik="frame"; a swing keyed on arcs (Clip.arc) turns no corner (the gate's
threshold) and its forearm twist never changes faster than ARM_TWIST_RATE a frame; a loop solved frame by frame ends on
the arm it started with; the clip meta asks check_anim for the ARC_KINK gate.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from rigkit import anim as A  # noqa: E402
from rigkit import arcs as ARC  # noqa: E402
from rigkit import common as C  # noqa: E402
from rigkit import pose as P  # noqa: E402
from rigkit import rig as RIG  # noqa: E402
from rigkit import skeleton as SK  # noqa: E402

VERBOSE = "--verbose" in sys.argv
RESULTS = []
PROP = "Prop_Stick"
STICK = 0.7   # m: the head of the stick, on its axis


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    show = detail and (VERBOSE or not ok)
    print("SELFTEST %-56s %s%s" % (name, "ok" if ok else "FAIL", ("   " + detail) if show else ""))


# --------------------------------------------------------------------------- metric and paths
def metric_tests():
    circle = [Vector((math.cos(math.radians(10 * i)), math.sin(math.radians(10 * i)), 0.0)) for i in range(60)]
    k, sh = ARC.path_kinks(circle, 0.01)
    check("circle at constant speed: no kink", not k and 9 < sh < 11, "%d kinks, sharpest %.1f" % (len(k), sh))
    corner = [Vector((0.05 * i, 0.0, 0.0)) for i in range(10)] + [Vector((0.45, 0.05 * i, 0.0)) for i in range(1, 10)]
    k, _ = ARC.path_kinks(corner, 0.01)
    check("a corner at speed: one kink", len(k) == 1 and abs(k[0][1] - 90.0) < 1.0, str(k))
    back, x = [], 0.0
    for v in (0.1, 0.06, 0.03, 0.012, 0.004, -0.004, -0.012, -0.03, -0.06, -0.1):
        x += v
        back.append(Vector((x, 0.0, 0.0)))
    k, _ = ARC.path_kinks(back, 0.01)
    check("ease into a stop, then back: no kink", not k, str(k))

    sw = (ARC.swing_plane(60, 10), ARC.swing_plane(60, -20, 10))
    p, q = ARC.swing(sw, 60, 150, PROP), ARC.swing(sw, 120, 160, PROP)
    b0, b1, bm = ARC.arc_blend(p, q, 0.0), ARC.arc_blend(p, q, 1.0), ARC.arc_blend(p, q, 0.5, lift=10.0)

    def same(u, v):
        return (max(abs(a - b) for a, b in zip(u["arm_L"]["reach"], v["arm_L"]["reach"])) < 1e-4 and
                Vector(u[PROP]["aim_c"]).angle(Vector(v[PROP]["aim_c"])) < 1e-3)
    check("arc_blend starts on p and ends on q", same(b0, p) and same(b1, q))
    mid_el = 0.5 * (p["arm_L"]["reach"][1] + q["arm_L"]["reach"][1])
    check("lift bulges the middle by its degrees", abs(bm["arm_L"]["reach"][1] - mid_el - 10.0) < 1e-6,
          "%.3f vs %.3f" % (bm["arm_L"]["reach"][1], mid_el + 10.0))
    sq = max(abs(Vector(ARC.arc_blend(p, q, t / 10.0)[PROP]["aim_c"]).dot(Vector(ARC.arc_blend(p, q, t / 10.0)[PROP]["front_c"])))
             for t in range(11))
    check("the edge stays square to the aim", sq < 1e-3, "worst dot %.2e" % sq)
    via = ARC.swing(sw, 150, 175, PROP)
    path = ARC.arc_path(p, q, via=via)
    d_via = Vector(path(0.5)[PROP]["aim_c"]).angle(Vector(via[PROP]["aim_c"]))
    d_straight = Vector(ARC.arc_blend(p, q, 0.5)[PROP]["aim_c"]).angle(Vector(via[PROP]["aim_c"]))
    check("arc_path via: ends on its poses, bends towards via", same(path(0.0), p) and same(path(1.0), q)
          and d_via < d_straight, "%.1f < %.1f deg" % (math.degrees(d_via), math.degrees(d_straight)))


# --------------------------------------------------------------------------- bake
def build_rig():
    for ob in list(bpy.data.objects):
        C.remove_object(ob)
    wide = {"flex": [-90, 180], "side": [-90, 180], "twist": [-90, 90]}
    spec = {"armature": "ArcRig", "mirror_x": False, "bones": [
        {"name": "Root", "head": [0, 0, 0], "tail": [0, 0, 0.2], "deform": False, "roll_z": [0, -1, 0]},
        {"name": "Hips", "head": [0, 0, 0.9], "tail": [0, 0, 1.1], "parent": "Root", "bend": [0, -1, 0]},
        {"name": "Chest", "head": [0, 0, 1.1], "tail": [0, 0, 1.45], "parent": "Hips", "bend": [0, -1, 0],
         "connect": True, "limits": {"flex": [-30, 40], "side": [-30, 30], "twist": [-45, 45]}},
        {"name": "UpperArm_L", "head": [0.15, 0, 1.35], "tail": [0.45, 0, 1.35], "parent": "Chest", "bend": [0, -1, 0],
         "limits": wide},
        {"name": "LowerArm_L", "head": [0.45, 0, 1.35], "tail": [0.72, 0, 1.35], "parent": "UpperArm_L",
         "bend": [0, -1, 0], "connect": True, "prebend": 3,
         "limits": {"flex": [0, 150], "side": [-5, 5], "twist": [-90, 90]}},
        {"name": "Hand_L", "head": [0.72, 0, 1.35], "tail": [0.8, 0, 1.35], "parent": "LowerArm_L", "bend": [0, 0, -1],
         "connect": True, "limits": {"flex": [-70, 70], "side": [-40, 40], "twist": [-30, 30]}},
        {"name": PROP, "head": [0.78, 0, 1.35], "tail": [0.78, 0, 1.35 + STICK], "parent": "Hand_L",
         "roll_z": [0, -1, 0]}]}
    rep = C.Report("selftest_arcs")
    arm = RIG.build(spec, rep)
    assert rep.ok, rep.errors
    return arm


def tip_path(arm, name):
    act = bpy.data.actions[name]
    C.assign_action(arm, act)
    return ARC.sample_tip(arm, PROP, Vector((0.0, STICK, 0.0)), int(act.frame_range[0]), int(act.frame_range[1]))


def per_frame(arm, name, bone):
    act = bpy.data.actions[name]
    C.assign_action(arm, act)
    sk = SK.Skeleton(arm)
    out = []
    for f in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        bpy.context.scene.frame_set(f)
        sk.read(arm)
        out.append((sk.get_anat(bone), arm.pose.bones[PROP].matrix.copy(), arm.pose.bones["Chest"].matrix.copy()))
    return out


def aim_error(state, goal_c, arm):
    """Degrees between the prop's axis on this frame and a chest-frame goal turned by the chest of this frame."""
    _, prop_m, chest_m = state
    rest = arm.data.bones["Chest"].matrix_local
    R = (chest_m.to_3x3() @ rest.to_3x3().inverted()).to_quaternion().to_matrix()
    return math.degrees(prop_m.to_3x3().col[1].angle(R @ Vector(goal_c)))


def bake_tests():
    arm = build_rig()
    sw = (ARC.swing_plane(60, 10), ARC.swing_plane(60, -20, 10))
    ready = ARC.swing(sw, 60, 150, PROP)
    top = ARC.swing(sw, 120, 160, PROP)
    hit = ARC.swing(sw, 10, 0, PROP)
    body = {"Chest": {"flex": 0.0, "twist": 0.0}}
    lean = {"Chest": {"flex": 15.0, "twist": -20.0}}

    def keys(c):
        c.key(0, P.merge(body, ready))
        c.key(10, P.merge(body, top))
        c.key(16, P.merge(lean, hit), ease="impact")
        c.key(30, P.merge(body, ready))
        return c

    ck = keys(A.Clip("Arc_Key", frames=30))
    cf = keys(A.Clip("Arc_Frame", frames=30))
    cf.arc(0, 10, ARC.arc_path(ready, top))
    cf.arc(10, 16, ARC.arc_path(top, hit))
    cf.arc(16, 30, ARC.arc_path(hit, ready, lift=10.0), pace=[(20, 0.3), (25, 0.75)])
    loop = A.Clip("Arc_Loop", frames=24, loop=True)
    loop.key(0, P.merge(body, ready))
    loop.key(12, P.merge(lean, top))
    loop.arc(0, 12, ARC.arc_path(ready, top))
    loop.arc(12, 24, ARC.arc_path(top, ready, lift=8.0))
    rep = C.Report("bake")
    for c in (ck, cf, loop):
        A.bake(arm, c, rep)
    check("clips bake", rep.ok, str(rep.errors))

    for name in ("Arc_Key", "Arc_Frame"):
        st = per_frame(arm, name, "LowerArm_L")
        errs = [aim_error(st[f], g[PROP]["aim_c"], arm) for f, g in ((0, ready), (10, top), (16, hit), (30, ready))]
        check("%s: the prop points where the keys ask (aim_c)" % name, max(errs) < 3.0,
              "worst %.2f deg" % max(errs))
    k, sh = ARC.path_kinks(tip_path(arm, "Arc_Frame"), ARC.MOVING * 1.45)
    check("swing keyed on arcs: no corner at the gate's threshold", not k, "%d kinks, sharpest %.1f deg" % (len(k), sh))
    st = per_frame(arm, "Arc_Frame", "LowerArm_L")
    jumps = [abs(st[i][0][2] - st[i - 1][0][2]) for i in range(1, len(st))]
    check("frames in order: the forearm twist changes <= ARM_TWIST_RATE a frame", max(jumps) <= P.ARM_TWIST_RATE + 0.5,
          "worst %.1f deg a frame" % max(jumps))
    st = per_frame(arm, "Arc_Loop", "UpperArm_L")
    seam = max(abs(a - b) for a, b in zip(st[0][0], st[-1][0]))
    check("a loop solved frame by frame ends on the arm it started with", seam < 0.5, "%.2f deg" % seam)
    meta = json.loads(bpy.data.actions["Arc_Frame"]["rk_clip"])
    meta_k = json.loads(bpy.data.actions["Arc_Key"]["rk_clip"])
    check("Clip.arc asks check_anim for the ARC_KINK gate", meta.get("arc_gate") and meta.get("ik") == "frame"
          and not meta_k.get("arc_gate") and meta_k.get("ik") == "key", "%s / %s" % (meta, meta_k))


def main():
    metric_tests()
    bake_tests()
    ok = all(RESULTS)
    print("SELFTEST", "OK" if ok else "FAILED", "(%d checks)" % len(RESULTS))
    if not ok:
        sys.exit(1)


main()
