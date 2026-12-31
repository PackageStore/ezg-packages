"""What the imported prefabs of the regression fixture hold, read from their YAML: the layers hidden in FigCraft against
their shown twins, the resized pill, the 0 px lines and the faded texts. Run by `figcraft_bridge_regress.py`; every check
returns its problems, none when it passes."""
import os
import re


def find_prefab(project, match):
    for base, _, files in os.walk(os.path.join(project, "Assets")):
        for f in files:
            if match(f):
                return os.path.join(base, f)
    return None


def split_yaml(path):
    with open(path, encoding="utf-8") as fh:
        docs = re.split(r"^--- !u!(\d+) &(-?\d+).*$", fh.read(), flags=re.M)
    return [(docs[i], docs[i + 1], docs[i + 2]) for i in range(1, len(docs) - 2, 3)]


def check_hidden_twins(project):
    """Reg-HiddenState: each <X>-Shown / <X>-Hidden pair has the same sprite (pixels), Image colour, CanvasGroup alpha."""
    return twins(project, lambda f: f == "Reg-HiddenState.prefab", "Reg-HiddenState", ("Plate", "Tag"))


def check_lib_hidden(project):
    """Reg-LibHidden: component prefab of the library master - Stroke-Hidden has the sprite / colour of Stroke-Shown."""
    return twins(project, lambda f: f.endswith(".prefab") and "Reg-LibButton" in f, "Reg-LibButton", ("Stroke",))


def check_slot_shape(project):
    """Reg-SlotShape: stroke-only rims in an instance slot - Rim-Shown / Rim-Hidden have a sprite (0.1.43: both empty,
    the twins still equal)."""
    return twins(project, lambda f: f == "Reg-SlotShape.prefab", "Reg-SlotShape", ("Rim",), need_sprite=True)


def twins(project, match, label, parts, need_sprite=False):
    path = find_prefab(project, match)
    if not path:
        return [f"no prefab {label}"]
    names, comps = {}, {}
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            continue
        go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
        if not go:
            continue
        if "m_Sprite:" in body and "m_Color:" in body:
            sprite = re.search(r"m_Sprite: \{fileID: (-?\d+)(?:, guid: (\w+))?", body)
            color = re.search(r"m_Color: \{r: ([\d.e-]+), g: ([\d.e-]+), b: ([\d.e-]+), a: ([\d.e-]+)\}", body)
            comps.setdefault(go.group(1), {})["image"] = (sprite.group(2) if sprite else None,
                                                         tuple(round(float(v), 3) for v in color.groups()) if color else None)
        elif re.search(r"^\s*m_Alpha: ", body, re.M) and "m_Interactable" in body:
            comps.setdefault(go.group(1), {})["group"] = round(float(re.search(r"m_Alpha: ([\d.e-]+)", body).group(1)), 3)
    by_name = {n: comps.get(fid, {}) for fid, n in names.items()}

    def pixels(guid):
        if not guid:
            return None
        for base, _, files in os.walk(os.path.join(project, "Assets")):
            for f in files:
                if f.endswith(".png.meta"):
                    p = os.path.join(base, f)
                    with open(p, encoding="utf-8", errors="ignore") as fh:
                        if f"guid: {guid}" in fh.read(2000):
                            from PIL import Image
                            im = Image.open(p[:-5]).convert("RGBA")
                            # premultiply: the colour of a fully clear pixel does not count
                            return im.size, [tuple(c * a // 255 for c in px[:3]) + (a,) for px in im.getdata() for a in (px[3],)]
        return "missing"

    def same(pa, pb):
        # a linear alpha curve measured on screen can differ by 1-3 levels between two layers at different places
        if not isinstance(pa, tuple) or not isinstance(pb, tuple) or pa[0] != pb[0]:
            return pa == pb
        return all(abs(x - y) <= 4 for u, v in zip(pa[1], pb[1]) for x, y in zip(u, v))

    bad = []
    for part in parts:
        a, b = by_name.get(f"{part}-Shown", {}), by_name.get(f"{part}-Hidden", {})
        ia, ib = a.get("image"), b.get("image")
        if not ia or not ib:
            bad.append(f"{part}: Image Shown {bool(ia)} / Hidden {bool(ib)}")
            continue
        if need_sprite and not (ia[0] and ib[0]):
            bad.append(f"{part}: no sprite (Shown {ia[0]} / Hidden {ib[0]})")
            continue
        if ia[1] != ib[1]:
            bad.append(f"{part}: colour Shown {ia[1]} != Hidden {ib[1]}")
        pa, pb = pixels(ia[0]), pixels(ib[0])
        if not same(pa, pb):
            bad.append(f"{part}: sprite Shown {ia[0]} != Hidden {ib[0]}" + (" (Hidden has no sprite)" if not ib[0] else ""))
        if a.get("group") != b.get("group"):
            bad.append(f"{part}: CanvasGroup alpha Shown {a.get('group')} != Hidden {b.get('group')}")
    return bad


def check_resized_pill(project):
    """Reg-ResizedPill: the screen prefab sets no m_Sprite override to empty (0.1.44: the resized pill lost its sprite)."""
    path = find_prefab(project, lambda f: f == "Reg-ResizedPill.prefab")
    if not path:
        return ["no imported prefab Reg-ResizedPill"]
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    empty = re.findall(r"propertyPath: m_Sprite\s+value:\s*\n\s+objectReference: \{fileID: 0\}", text)
    return [f"{len(empty)} m_Sprite override(s) set to empty (the pill becomes a flat square)"] if empty else []


def zero_rect_images(path):
    """Nodes with a sprite Image whose rect is 0 wide or tall (equal anchors on that axis, sizeDelta 0): draws nothing."""
    names, rects, sprites = {}, {}, set()
    vec = r"\{{x: ([-\d.e]+), y: ([-\d.e]+)\}}"
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            continue
        go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
        if not go:
            continue
        if cls == "224":
            rects[go.group(1)] = {k: tuple(float(v) for v in re.search(rf"m_{k}: " + vec.format(), body).groups())
                                  for k in ("AnchorMin", "AnchorMax", "SizeDelta")}
        elif re.search(r"m_Sprite: \{fileID: [1-9]", body):
            sprites.add(go.group(1))
    bad = []
    for go in sprites & set(rects):
        r = rects[go]
        flat = [axis for a, axis in ((0, "w"), (1, "h"))
                if abs(r["AnchorMax"][a] - r["AnchorMin"][a]) < 1e-6 and abs(r["SizeDelta"][a]) < 0.5]
        if flat:
            bad.append(f"{names.get(go, go)} ({'/'.join(flat)} 0)")
    return sorted(bad)


def check_zero_line(project):
    """Reg-ZeroLine: both lines have an Image (a line layer had none), and no sprite Image is 0 tall or wide."""
    path = find_prefab(project, lambda f: f == "Reg-ZeroLine.prefab")
    if not path:
        return ["no imported prefab Reg-ZeroLine"]
    speakers, images = set(), set()
    for cls, fid, body in split_yaml(path):
        if cls == "1" and re.search(r"^\s*m_Name: Speaker$", body, re.M):
            speakers.add(fid)
        elif cls == "114" and re.search(r"m_Sprite: \{fileID: [1-9]", body):
            images.add(re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body).group(1))
    bad = [f"{len(speakers & images)} of 2 lines have a sprite"] if len(speakers & images) != 2 else []
    return bad + [f"sprite Image with rect {n}" for n in zero_rect_images(path)]


def check_text_opacity(project):
    """Reg-TextOpacity: Faded-Body / Faded-Display have CanvasGroup alpha < 1, Faded-Hidden is off (m_IsActive 0)."""
    path = find_prefab(project, lambda f: f == "Reg-TextOpacity.prefab")
    if not path:
        return ["no imported prefab Reg-TextOpacity"]
    names, active, alpha = {}, {}, {}
    for cls, fid, body in split_yaml(path):
        if cls == "1":
            m = re.search(r"^\s*m_Name: (.*)$", body, re.M)
            names[fid] = m.group(1).strip() if m else ""
            a = re.search(r"^\s*m_IsActive: (\d)", body, re.M)
            active[fid] = a is None or a.group(1) == "1"
        elif cls == "225":
            go = re.search(r"m_GameObject: \{fileID: (-?\d+)\}", body)
            if go:
                alpha[go.group(1)] = float(re.search(r"m_Alpha: ([\d.e-]+)", body).group(1))
    by_name = {n: fid for fid, n in names.items()}
    bad = []
    for name in ("Faded-Body", "Faded-Display"):
        fid = by_name.get(name)
        if fid is None:
            bad.append(f"no {name}")
        elif alpha.get(fid, 1.0) >= 0.99:
            bad.append(f"{name} has no CanvasGroup alpha < 1 (opacity 0.45 lost)")
    fid = by_name.get("Faded-Hidden")
    if fid is None:
        bad.append("no Faded-Hidden")
    elif active[fid]:
        bad.append("Faded-Hidden (hidden in FigCraft) is on")
    return bad
