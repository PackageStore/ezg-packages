"""arcs: the path of a hand-held prop must bend smoothly (principle "Arcs", QuyChuan 7.6), a gate and the tools to key it.

Gate (check_anim ARC_KINK, tests/measure_arcs.py): the head of every hand-held prop (prop_tip: on its axis, as far out
as its mesh) is sampled SUBSTEPS times a frame, as Unity plays the baked linear keys. A kink is a turn of that path
sharper than KINK_DEG between two sub-steps while the head keeps moving at about the same speed: both sub-steps longer
than MOVING x the character height, the shorter at least SPEED_RATIO of the longer. A turn where the speed collapses or
builds up (the dead stop of a contact, the start of a strike out of its hold, the top of a wind-up eased into) is a
reversal, not a corner. What it measures is the smoothness of a path built by code: measured with tests/measure_arcs.py
on 2026-09-30, heavy-axe chops built on arcs that the user accepted peak at 28-40 deg, the chops the user rejected
("những đường thẳng gãy") at 40-143 deg, and the hand-keyed two-hand sword attacks of the ExplosiveLLC pack (the team's
reference) turn 33-144 deg on fast strikes, 0-10 kinks a clip. So it is an error only where the clip asks for it
(Clip.arc turns it on, or --arc-gate all), never a rule for hand-keyed clips; check_anim measures every clip anyway.

Keying on arcs (reference/specs.md "Arcs"): a swing is designed as curves in the frame of the chest (as "reach" is):
the grip on a circle round the shoulder on an arm plane, the prop on its own swing plane with a wrist cock
(swing_plane, swing); between two such poses the grip moves by its azimuth / elevation round the shoulder and the prop
turns on the great circle between its directions, its edge carried along (arc_blend); a way back that must bend out
round the body goes through a control pose (arc_path with via). Clip.arc(f0, f1, path) keys the arm and the prop on
that path on EVERY frame (the clip then solves the IK on every frame, in order: Clip(ik="frame")).
"""
import math

from mathutils import Quaternion, Vector

SUBSTEPS = 4
KINK_DEG = 45.0      # arc-designed chops the user accepted peak at 28-40 (tip on the axis), rejected ones 52-143
MOVING = 0.01          # x character height, per sub-step: 1.5 cm on a 1.46 m character
SPEED_RATIO = 1.0 / 3.0


# --------------------------------------------------------------------------- the gate's metric
def path_kinks(pts, moving, kink_deg=KINK_DEG, speed_ratio=SPEED_RATIO, substeps=SUBSTEPS):
    """Corners of a sampled path pts[i] (Vector, sample i at frame i / substeps) while it moves at a steady speed.
    Returns (kinks, sharpest): kinks = [(frame, turn deg, (step before, step after) m)]; sharpest = the largest turn
    between two moving sub-steps (kink or not), to see the margin."""
    kinks, sharpest = [], 0.0
    for i in range(1, len(pts) - 1):
        a, b = pts[i] - pts[i - 1], pts[i + 1] - pts[i]
        la, lb = a.length, b.length
        if la < moving or lb < moving:
            continue
        if min(la, lb) < speed_ratio * max(la, lb):
            continue   # a stop or a start: a reversal, not a corner
        turn = math.degrees(a.angle(b))
        sharpest = max(sharpest, turn)
        if turn > kink_deg:
            kinks.append((round(i / float(substeps), 2), round(turn, 1), (round(la, 3), round(lb, 3))))
    return kinks, sharpest


def prop_tip(arm, bone, mesh_obs):
    """The point of `bone`'s rest space that stands for the head of its prop: on the prop's axis (the bone's Y, grip ->
    head, as "aim"), as far out as its mesh reaches (the tip of a blade, the top of an axe head). On the axis, not the
    farthest vertex itself: the corner of an axe blade 25 cm off the handle loops round whenever the axe rolls about its
    handle, which is not the path the eye follows. None when the bone has no mesh or the mesh does not reach out."""
    import numpy as np
    from . import common as C
    rest = arm.matrix_world @ arm.data.bones[bone].matrix_local
    inv = rest.inverted()
    far = None
    for ob in mesh_obs:
        co = C.world_coords(ob)
        if not len(co):
            continue
        local = np.array([tuple(inv @ Vector(p)) for p in co[:: max(1, len(co) // 4000)]])
        y = float(local[:, 1].max())
        far = y if far is None else max(far, y)
    return Vector((0.0, far, 0.0)) if far is not None and far > 0.0 else None


def sample_tip(arm, bone, tip, f0, f1, substeps=SUBSTEPS):
    """World positions of `tip` (rest space of `bone`) at every sub-step of frames f0..f1 of the assigned action."""
    import bpy
    sc = bpy.context.scene
    out = []
    for f in range(f0, f1):
        for s in range(substeps):
            sc.frame_set(f, subframe=s / float(substeps))
            out.append(arm.matrix_world @ arm.pose.bones[bone].matrix @ tip)
    sc.frame_set(f1)
    out.append(arm.matrix_world @ arm.pose.bones[bone].matrix @ tip)
    return out


# --------------------------------------------------------------------------- designing swings
def swing_plane(tilt, yaw=0.0, rise=0.0, side="L"):
    """A swing plane in the frame of the chest (the frame of "reach"): (a, b), a = where angle 0 points (ahead, turned
    `yaw` deg out to the arm's side and raised `rise` deg: a body that leans into a contact makes a contact keyed level
    in the chest frame land low), b = angle 90 (up, tipped `tilt` deg out to the arm's side; 90 = level, out to that
    side), square to a. Character facing -y, his left +x."""
    sx = 1.0 if side == "L" else -1.0
    ay, t, r = math.radians(yaw), math.radians(tilt), math.radians(rise)
    up = Vector((0.0, 0.0, 1.0))
    a = Vector((sx * math.sin(ay), -math.cos(ay), 0.0)) * math.cos(r) + up * math.sin(r)
    out = Vector((sx * math.cos(ay), math.sin(ay), 0.0))
    b = up * math.cos(t) + out * math.sin(t)
    return a, (b - a * a.dot(b)).normalized()


def swing(sw, grip_deg, prop_deg, prop, ext=0.95, side="L"):
    """The arm and the prop on a swing sw = (arm plane, prop plane) (swing_plane): the grip at `grip_deg` round the
    shoulder on the arm plane, the prop pointing at `prop_deg` on the prop plane, both turning the same way (prop - grip
    = the wrist cock: cocked behind on a wind-up, whipping past the arm at the contact). Two planes because the grip
    often has to stay out to the side (the pommel of a long weapon swung across the middle goes into the belly) while
    the blade lands across the front. The edge leads towards smaller angles (tangent to its arc: the prop never rolls
    round its handle). Returns a pose part {"arm_<side>": {"reach": ...}, prop: {"aim_c": ..., "front_c": ...}}."""
    sx = 1.0 if side == "L" else -1.0
    (a, b), (ax, bx) = sw
    g, x = math.radians(grip_deg), math.radians(prop_deg)
    u = a * math.cos(g) + b * math.sin(g)
    aim = ax * math.cos(x) + bx * math.sin(x)
    edge = ax * math.sin(x) - bx * math.cos(x)
    az = math.degrees(math.atan2(sx * u.x, -u.y))
    el = math.degrees(math.asin(max(-1.0, min(1.0, u.z))))
    return {"arm_" + side: {"reach": [az, el, ext]},
            prop: {"aim_c": [round(c, 5) for c in aim], "front_c": [round(c, 5) for c in edge]}}


def _parts(p):
    """(arm key, prop key) of a pose part: the arm with a "reach", the prop with an "aim_c" or "aim"."""
    arm = next((k for k, v in p.items() if k.startswith("arm_") and isinstance(v, dict) and "reach" in v), None)
    prop = next((k for k, v in p.items() if isinstance(v, dict) and ("aim_c" in v or "aim" in v)), None)
    return arm, prop


def arc_blend(p, q, t, lift=0.0):
    """The arm and the prop `t` of the way from pose part p to q on arcs: the grip by its azimuth, elevation and
    extension round the shoulder (+ `lift` deg of elevation in the middle, sin^2 so it eases in and out at both ends:
    the way bulges up), the prop on the great circle between its two directions (slerp), its edge carried along by the
    rotation that takes the aim round that circle, the roll it still needs to end on q's edge spread evenly (a straight
    blend of two nearly opposite edges rolled the prop ~180 deg in a few frames and flipped the forearm)."""
    arm, prop = _parts(p)
    out = {}
    if arm:
        ra, rb = p[arm]["reach"], q[arm]["reach"]
        reach = [ra[i] + t * (rb[i] - ra[i]) for i in range(3)]
        reach[1] += lift * math.sin(math.pi * t) ** 2
        out[arm] = dict(p[arm], reach=reach)
    if prop:
        ka, kf = ("aim_c", "front_c") if "aim_c" in p[prop] else ("aim", "front")
        ap, aq = Vector(p[prop][ka]).normalized(), Vector(q[prop][ka]).normalized()
        aim = ap.slerp(aq, t) if ap.dot(aq) > -0.9999 else ap
        fp = Vector(p[prop].get(kf, (0.0, 0.0, 1.0)))
        fq = Vector(q[prop].get(kf, (0.0, 0.0, 1.0)))
        fp = (fp - ap * fp.dot(ap)).normalized()
        fq = (fq - aq * fq.dot(aq)).normalized()
        carried = ap.rotation_difference(aq) @ fp
        roll = math.atan2(aq.dot(carried.cross(fq)), carried.dot(fq))
        fr = Quaternion(aim, roll * t) @ (ap.rotation_difference(aim) @ fp)
        fr = (fr - aim * fr.dot(aim)).normalized()
        out[prop] = dict(p[prop], **{ka: [round(c, 5) for c in aim], kf: [round(c, 5) for c in fr]})
    return out


def arc_path(p, q, via=None, lift=0.0):
    """A path t (0..1) -> pose part from p to q: one arc_blend, or with `via` a quadratic curve that has via as its
    control point (de Casteljau on arc_blend: it bends towards via without passing through it, smooth all the way; two
    blends p -> via -> q meet at a corner). `lift` bulges the way up (on the second half with via)."""
    if via is None:
        return lambda t: arc_blend(p, q, t, lift)
    return lambda t: arc_blend(arc_blend(p, via, t), arc_blend(via, q, t, lift), t)
