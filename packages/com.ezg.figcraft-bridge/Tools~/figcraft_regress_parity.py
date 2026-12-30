"""Frames and checks of `figcraft_bridge_regress.py` for what 0.1.54 took over from com.ezg.figma-bridge.

  Reg-DeepOverride  a card sets a text size two instances deep, and the card comes before the components it places:
                    its prefab showed the master's value; placed twice, once with a layer opacity
  Reg-ModeRecolour  a two-colour icon recoloured by a variable mode, no override entry: placed in a component, placed in
                    a frame, and in the default mode
  Reg-CropPast      image crops inside the image, past one edge and past every edge
  Reg-TextRuns      a run of another size, colour or weight in one text
"""
import glob
import hashlib
import os
import re

FACE = "#2A1E14"
GOLD = "#E5BE45"
INK = "#F2E6C8"
RED = "#8C2F1F"
GREEN = "#5AC83C"
MASTER_Y = 900  # under every other master of the Components page
DEEP_SIZE = 44


def masters(s):
    """Masters on the Components page. Returns the refs `frames` places."""
    outer = s.node("frame", "Reg-DeepCard", None, 0, MASTER_Y, 260, 160, {"fill": FACE, "cornerRadius": 16, "clip": False})
    s.add("component.create", {"ids": [{"$ref": outer}]})
    inner = s.node("frame", "Reg-DeepSlot", None, 400, MASTER_Y, 200, 90, {"fill": RED, "cornerRadius": 12, "clip": False})
    s.text("Count", inner, 20, 20, "28", display=True, size=28, fill=INK)
    s.add("component.create", {"ids": [{"$ref": inner}]})
    middle = s.node("frame", "Reg-DeepRow", None, 0, MASTER_Y + 240, 220, 110, {"fill": GOLD, "cornerRadius": 12, "clip": False})
    s.add("component.create", {"ids": [{"$ref": middle}]})
    s.add("instance.create", {"component": {"$ref": inner}, "parent": {"$ref": middle}, "x": 10, "y": 10}, "deepSlot")
    s.add("instance.create", {"component": {"$ref": middle}, "parent": {"$ref": outer}, "x": 20, "y": 25}, "deepRow")
    s.add("node.find", {"root": {"$ref": "deepRow"}, "name": "Count"}, "deepCount")
    s.add("node.set", {"ids": [{"$ref": "deepCount", "field": "ids/0"}], "props": {"characters": "30", "fontSize": DEEP_SIZE}})

    s.add("variable.createCollection", {"name": "RegModes", "modes": ["Normal", "Event"]})
    s.add("variable.create", {"collection": "RegModes", "name": "RegFace", "type": "color",
                              "values": {"Normal": "#3A2A1C", "Event": GOLD}})
    icon = s.node("frame", "Reg-ModeIcon", None, 700, MASTER_Y, 140, 140, {"fills": [], "clip": False})
    disc = s.node("vector", "Disc", icon, 0, 0, 140, 140, {"fill": GOLD}, path="M 70 0 L 140 70 L 70 140 L 0 70 Z")
    s.node("vector", "Mark", icon, 45, 45, 50, 50, {"fill": RED}, path="M 0 0 L 50 0 L 25 50 Z")
    s.add("variable.bind", {"ids": [{"$ref": disc}], "field": "fill", "variable": "RegFace"})
    s.add("component.create", {"ids": [{"$ref": icon}]})
    card = s.node("frame", "Reg-ModeCard", None, 1000, MASTER_Y, 200, 200, {"fill": FACE, "cornerRadius": 16, "clip": False})
    # a rectangle beside the icon: a frame of vectors only would be drawn as one image, icon included
    s.node("rectangle", "Base", card, 10, 180, 180, 10, {"fill": INK})
    s.add("instance.create", {"component": {"$ref": icon}, "parent": {"$ref": card}, "x": 30, "y": 30}, "modeInCard")
    s.add("variable.setMode", {"ids": [{"$ref": "modeInCard"}], "collection": "RegModes", "mode": "Event"})
    s.add("component.create", {"ids": [{"$ref": card}]})
    return {"deep": outer, "icon": icon, "card": card}


def frames(s, frame, refs, art, index):
    f = frame(s, "Reg-DeepOverride", index)
    s.add("instance.create", {"component": {"$ref": refs["deep"]}, "parent": {"$ref": f}, "x": 60, "y": 60}, "deep0")
    # a layer opacity adds a CanvasGroup to the placed instance: its id has to survive the repeat import.
    # Nearly opaque: a CanvasGroup fades each graphic alone, so stacked plates show through at a lower opacity
    s.add("instance.create", {"component": {"$ref": refs["deep"]}, "parent": {"$ref": f}, "x": 60, "y": 240}, "deepFaded")
    s.add("node.set", {"ids": [{"$ref": "deepFaded"}], "props": {"opacity": 0.95}})

    f = frame(s, "Reg-ModeRecolour", index + 1)
    s.add("instance.create", {"component": {"$ref": refs["card"]}, "parent": {"$ref": f}, "x": 40, "y": 40}, "mode0")
    for k, mode in enumerate(("Normal", "Event")):
        panel = s.node("frame", f"Panel-{mode}", f, 280, 20 + k * 200, 180, 180, {"fill": FACE, "clip": False})
        s.node("rectangle", "Base", panel, 10, 165, 160, 8, {"fill": INK})
        s.add("instance.create", {"component": {"$ref": refs["icon"]}, "parent": {"$ref": panel}, "x": 20, "y": 20}, f"mode{mode}")
        if mode == "Event":
            s.add("variable.setMode", {"ids": [{"$ref": "modeEvent"}], "collection": "RegModes", "mode": mode})

    f = frame(s, "Reg-CropPast", index + 2)
    for k, (name, crop) in enumerate((("Inside", [0.5, 0, 0, 0.5, 0.25, 0.1]), ("PastTop", [0.8, 0, 0, 1.0, 0.1, -0.15]),
                                      ("PastAll", [1.5, 0, 0, 1.5, -0.25, -0.35]))):
        cell = s.node("frame", f"Cell-{name}", f, 20 + k * 190, 100, 180, 180, {"fill": GREEN, "clip": False})
        ref = f"crop{k}"
        s.add("image.place", {"path": art, "parent": {"$ref": cell}, "x": 10, "y": 10, "width": 160, "height": 160,
                              "name": f"Crop-{name}"}, ref)
        s.add("node.set", {"ids": [{"$ref": ref}], "props": {
            "fills": [{"type": "image", "image": {"$ref": ref, "field": "image"}, "scaleMode": "crop",
                       "scale_mode": "crop", "crop": crop}]}})

    f = frame(s, "Reg-TextRuns", index + 3)
    panel = s.node("frame", "Panel", f, 30, 30, 540, 360, {"fill": FACE, "cornerRadius": 16})
    for k, (name, text, start, style) in enumerate((
            ("Run-Colour", "Time left: 23h 59m", 11, {"textFills": [GREEN]}),
            ("Run-Size", "638 +11", 4, {"fontSize": 30, "textFills": [GREEN]}),
            ("Run-Plain", "Same style twice", 5, {"fontSize": 48}))):
        ref = s.text(name, panel, 30, 30 + k * 105, text, display=True, size=48)
        s.add("text.style", {"id": {"$ref": ref}, "start": start, "end": len(text), **style})


def prefab(project, name):
    hits = glob.glob(os.path.join(glob.escape(project), "Assets", "**", f"{name}.prefab"), recursive=True)
    return hits[0] if hits else None


def check_deep_override(project):
    path = prefab(project, "Reg-DeepCard")
    if not path:
        return ["no component prefab Reg-DeepCard"]
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    size = re.search(rf"propertyPath: m_fontSize\n\s*value: {DEEP_SIZE}\b", text)
    return [] if size else [f"Reg-DeepCard.prefab lost the font size {DEEP_SIZE} it sets inside its instance of Reg-DeepRow"]


def check_text_runs(project):
    path = prefab(project, "Reg-TextRuns")
    if not path:
        return ["no imported prefab Reg-TextRuns"]
    with open(path, encoding="utf-8") as fh:
        texts = re.findall(r"^\s*m_text: (.*)$", fh.read(), re.M)
    bad = [f"no run tag {tag} ({texts})" for tag in ("<color=#5AC83C", "<size=62.5%>") if not any(tag in t for t in texts)]
    if not any("Same style twice" in t for t in texts):
        bad.append("a run with the layer's own style got a tag")
    return bad


def object_ids(project):
    """The object ids of every Reg-* prefab, in the import folder and among the components."""
    found = {}
    for path in glob.glob(os.path.join(glob.escape(project), "Assets", "**", "Reg-*.prefab"), recursive=True):
        with open(path, encoding="utf-8") as fh:
            found[os.path.relpath(path, project)] = sorted(re.findall(r"^--- !u!\d+ &(-?\d+)", fh.read(), re.M))
    return found


def check_repeat(before, after):
    """The same document imported again keeps every object id, so a prefab not imported with it keeps its overrides."""
    if not before:
        return ["nothing was imported"]
    return [f"{path}: other object ids after a repeat import" for path in sorted(before) if after.get(path) != before[path]]
