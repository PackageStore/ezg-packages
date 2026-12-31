"""Frames and checks of `figcraft_bridge_regress.py` for kit components game code fills at run time (0.1.56).

  Reg-WrappedText  a text component (auto layout, 2 px top padding, one text) placed hugging, wider and aligned left /
                   centre / right, and taller: with `StretchWrappedText` the text covers the box, has no
                   ContentSizeFitter, and is drawn in the same place
  Reg-IconFrame    icon components whose one layer `Shape` is an image drawn a margin inside the box (fit, off centre;
                   fill, cropped), at three sizes: with `IconShapeLayer` = Shape the layer covers the box and its sprite
                   carries the margin

A check whose setting is off in the settings asset of the run is skipped; the visual check scores both frames anyway.
"""
import glob
import os
import re

FACE = "#2A1E14"
GOLD = "#E5BE45"
MASTER_Y = 1400  # under the masters of figcraft_regress_parity
LAYER = "Shape"
SCALED = {"horizontal": "scale", "vertical": "scale"}
FITTER_GUID = "3245ec927659c4140ac4f8d17403cc18"
ICONS = (("Reg-Icon", (4, 14, 88, 60), "fit"), ("Reg-IconCrop", (8, 20, 80, 50), "fill"))


def icon_art(art, folder):
    """The panel art at 4 times its size: a kit's icon art has more pixels than the icon box, and the margin of a framed
    icon is whole pixels of its art."""
    from PIL import Image
    path = os.path.join(folder, "icon.png")
    with Image.open(art) as im:
        im.convert("RGBA").resize((im.width * 4, im.height * 4), Image.LANCZOS).save(path)
    return path


def masters(s, art, folder):
    """Masters on the Components page. Returns the refs `frames` places."""
    box = s.node("frame", "Reg-TextBox", None, 0, MASTER_Y, 160, 60,
                 {"fills": [], "clip": False, "layout": "horizontal", "gap": 0, "padding": [2, 0, 0, 0],
                  "crossAlign": "center", "sizingH": "hug", "sizingV": "hug"})
    s.text("Label", box, 0, 0, "Label", display=True, size=40, fill=GOLD)
    s.add("component.create", {"ids": [{"$ref": box}]})
    refs = {"text": box}
    art = icon_art(art, folder)
    for k, (name, (x, y, w, h), mode) in enumerate(ICONS):
        icon = s.node("frame", name, None, 400 + k * 200, MASTER_Y, 96, 96, {"fills": [], "clip": False})
        ref = f"kitShape{k}"
        s.add("image.place", {"path": art, "parent": {"$ref": icon}, "x": x, "y": y, "width": w, "height": h,
                              "name": LAYER}, ref)
        s.add("node.set", {"ids": [{"$ref": ref}], "props": {
            "x": x, "y": y, "width": w, "height": h, "constraints": SCALED,
            "fills": [{"type": "image", "image": {"$ref": ref, "field": "image"}, "scaleMode": mode, "scale_mode": mode}]}})
        s.add("component.create", {"ids": [{"$ref": icon}]})
        refs[name] = icon
    return refs


def frames(s, frame, refs, index):
    f = frame(s, "Reg-WrappedText", index)
    s.add("instance.create", {"component": {"$ref": refs["text"]}, "parent": {"$ref": f}, "x": 30, "y": 20}, "kitHug")
    for k, (align, height) in enumerate((("min", 60), ("center", 60), ("max", 60), ("center", 110))):
        plate = s.node("frame", f"Plate-{k}", f, 30, 85 + k * 72, 420, height, {"fill": FACE, "clip": False})
        ref = f"kitText{k}"
        s.add("instance.create", {"component": {"$ref": refs["text"]}, "parent": {"$ref": plate}, "x": 0, "y": 0}, ref)
        s.add("node.set", {"ids": [{"$ref": ref}], "props": {
            "sizingH": "fixed", "sizingV": "fixed", "width": 420, "height": height, "mainAlign": align}})

    f = frame(s, "Reg-IconFrame", index + 1)
    for row, (name, _, _) in enumerate(ICONS):
        for k, (size, x) in enumerate(((96, 40), (48, 170), (144, 260))):
            plate = s.node("frame", f"Plate-{name}-{size}", f, x, 30 + row * 190, size, size, {"fill": FACE, "clip": False})
            ref = f"kitIcon{row}_{k}"
            s.add("instance.create", {"component": {"$ref": refs[name]}, "parent": {"$ref": plate}, "x": 0, "y": 0}, ref)
            if size != 96:
                s.add("node.set", {"ids": [{"$ref": ref}], "props": {"width": size, "height": size}})


def documents(project, name):
    """{file id: (class, body)} of an imported prefab, None when the import wrote none."""
    hits = glob.glob(os.path.join(glob.escape(project), "Assets", "**", f"{name}.prefab"), recursive=True)
    if not hits:
        return None
    with open(hits[0], encoding="utf-8") as fh:
        parts = re.split(r"^--- !u!(\d+) &(-?\d+).*$", fh.read(), flags=re.M)
    return {parts[i + 1]: (parts[i], parts[i + 2]) for i in range(1, len(parts) - 2, 3)}


def layer(docs, name):
    """(RectTransform body, script component bodies) of the object called `name`."""
    named = rf"^\s*m_Name: {re.escape(name)}$"
    fid = next((f for f, (cls, body) in docs.items() if cls == "1" and re.search(named, body, re.M)), None)
    own = [(cls, body) for cls, body in docs.values() if fid and f"m_GameObject: {{fileID: {fid}}}" in body]
    return next((body for cls, body in own if cls == "224"), ""), [body for cls, body in own if cls == "114"]


def covers(rect):
    return "m_AnchorMin: {x: 0, y: 0}" in rect and "m_AnchorMax: {x: 1, y: 1}" in rect


def check_wrapped_text(project):
    docs = documents(project, "Reg-TextBox")
    if docs is None:
        return ["no component prefab Reg-TextBox"]
    rect, _ = layer(docs, "Label")
    bad = [] if covers(rect) else ["the text of Reg-TextBox does not cover its box"]
    for name in ("Reg-TextBox", "Reg-WrappedText"):
        if any(FITTER_GUID in body for _, body in (documents(project, name) or {}).values()):
            bad.append(f"{name}.prefab has a ContentSizeFitter")
    return bad


def sprite_path(project, image):
    guid = re.search(r"m_Sprite: \{fileID: -?\d+, guid: (\w+)", image)
    for meta in glob.glob(os.path.join(glob.escape(project), "Assets", "**", "*.png.meta"), recursive=True) if guid else ():
        with open(meta, encoding="utf-8") as fh:
            if guid.group(1) in fh.read(200):
                return meta[:-len(".meta")]
    return None


def check_icon_frame(project):
    from PIL import Image
    bad = []
    for name, _, _ in ICONS:
        docs = documents(project, name)
        if docs is None:
            bad.append(f"no component prefab {name}")
            continue
        rect, parts = layer(docs, LAYER)
        image = next((body for body in parts if "m_Sprite:" in body), "")
        if not covers(rect) or "m_SizeDelta: {x: 0, y: 0}" not in rect:
            bad.append(f"{name}: the picture does not cover its icon box")
        if "m_PreserveAspect: 1" not in image:
            bad.append(f"{name}: the picture does not keep its aspect")
        path = sprite_path(project, image)
        if not path or "_icon-" not in os.path.basename(path):
            bad.append(f"{name}: no framed sprite ({path and os.path.basename(path)})")
            continue
        with Image.open(path) as picture:
            if abs(picture.width - picture.height) > 1:
                bad.append(f"{name}: framed sprite {picture.width} x {picture.height}, its box is square")
    return bad


def check(project, settings):
    """(name, problems, what passed) of every check whose setting is on in the settings asset's fields."""
    out = []
    if settings.get("StretchWrappedText") == "1":
        out.append(("Reg-WrappedText", check_wrapped_text(project), "the text covers its box and has no fitter"))
    if settings.get("IconShapeLayer") == LAYER:
        out.append(("Reg-IconFrame", check_icon_frame(project), "the picture covers its icon box, its sprite holds the margin"))
    return out
