#!/usr/bin/env python3
"""FigCraft kit library helper: cluster files use the masters of a kit file through a FigCraft library.

  python3 <bridge>/Tools~/figcraft_kitlib.py add <cluster.figcraft>... --kit <kit.figcraft>   # enable the kit as a library
  python3 <bridge>/Tools~/figcraft_kitlib.py publish --kit <kit.figcraft>                     # library.publish (after each master edit)
  python3 <bridge>/Tools~/figcraft_kitlib.py update <cluster.figcraft>... [--drop-lost]       # take the new kit, keep overrides, relink
  python3 <bridge>/Tools~/figcraft_kitlib.py relink <file.figcraft>...                        # library paths -> relative to the file
  python3 <bridge>/Tools~/figcraft_kitlib.py restore <before.figcraft> <file.figcraft> [--want want.json] [--write]

Works around a FigCraft defect: editing a master, or a cluster file taking a library update (library.acceptUpdates), drops
the pluginData overrides of instance children (FigCraft keeps no pluginData override in `overrides`) and their own text
runs / styles. `update` snapshots them before acceptUpdates, puts them back by id (or by layer path from the outermost
instance when the id is gone), checks again, and restores the original file when anything still differs or a layer with
its own data is gone (unless --drop-lost).

`restore`: copy the file to <before> BEFORE editing a master; after saving, it compares the pluginData of every node in
both copies and puts back the <before> value (`--want` = {id: pluginData} for nodes changed on purpose or new). Without
--write it only prints the node.set steps.

FigCraft (>= 0.19) records a library as `path` (absolute, the adding worktree's) and `relative` (to the cluster file) and
reads `path` first, so an absolute path into another worktree opens that worktree's kit. `relink` (also run after add /
update) writes both as the path relative to the cluster file; a path outside --root is mapped onto the same tail inside it.

Exit 0 = done, 1 = a figcraft-cli step failed or update was rolled back, 2 = could not run.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figcraft_import as fi  # noqa: E402

TIMEOUT = 300


def log(msg):
    print(f"[figcraft_kitlib] {msg}", flush=True)


def die(code, msg):
    log(msg)
    sys.exit(code)


# ---------------------------------------------------------------- document

def read_doc(path):
    """document.json of a .figcraft archive (no figcraft-cli needed)."""
    try:
        with zipfile.ZipFile(path) as z:
            return fi.resolve_mirrors(json.loads(z.read("document.json")), plugin_data=False)
    except (OSError, KeyError, zipfile.BadZipFile, ValueError) as exc:
        die(2, f"cannot read {path}: {exc}")


class Doc:
    def __init__(self, d):
        self.d = d
        self.n = {int(k): v for k, v in d["nodes"].items()}


# ---------------------------------------------------------------- figcraft-cli

_IN_PLACE = None


def in_place_flag():
    """figcraft-cli >= 0.19 refuses --out equal to --in without --in-place; 0.18 has no such flag."""
    global _IN_PLACE
    if _IN_PLACE is None:
        r = subprocess.run([fi.find_cli(), "run", "--help"], capture_output=True, text=True)
        _IN_PLACE = ["--in-place"] if "--in-place" in r.stdout else []
    return _IN_PLACE


def run(steps, path, write=True):
    """Run a step array on `path` (written in place; write=False only reads). Returns the result lines."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(steps, fh)
    out = ["--out", path] + in_place_flag() if write else []
    try:
        r = subprocess.run([fi.find_cli(), "run", fh.name, "--in", path] + out, capture_output=True, text=True,
                           timeout=TIMEOUT)
    finally:
        os.unlink(fh.name)
    if r.returncode != 0 and "no changes to publish" in r.stdout:
        log(f"{path}: nothing new to publish")
        return [{}]
    if r.returncode != 0:
        die(1, f"figcraft-cli failed on {path}:\n{r.stdout[-1200:]}\n{r.stderr[-800:]}")
    return [json.loads(line) for line in r.stdout.splitlines() if line.startswith("{")]


# ---------------------------------------------------------------- relink

def _checkout(path):
    """Git top level holding `path` (a nested worktree has its own), or None."""
    folder = os.path.dirname(path)
    while folder and not os.path.isdir(folder):
        folder = os.path.dirname(folder)
    r = subprocess.run(["git", "-C", folder or ".", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return os.path.realpath(r.stdout.strip()) if r.returncode == 0 else None


def rel(p, owner, root):
    """Library path `p` (absolute, or relative to the cluster file `owner`) -> relative to `owner`'s folder.
    A path into another checkout (a worktree, nested under the root or not) -> the longest tail of it that exists in
    the root's own checkout."""
    base = os.path.dirname(os.path.abspath(owner))
    p = os.path.abspath(os.path.join(base, p))
    home = _checkout(os.path.join(root, "x"))
    if not p.startswith(root + os.sep) or (home and _checkout(p) not in (None, home)):
        parts = p.split(os.sep)
        for k in range(1, len(parts)):
            cand = os.path.join(root, *parts[k:])
            if os.path.exists(cand) and _checkout(cand) in (None, home):
                p = cand
                break
    return os.path.relpath(p, base)


def relink(path, root):
    """Rewrite libraries.enabled[].path in document.json; every other archive entry (images) is kept as is."""
    with zipfile.ZipFile(path) as z:
        doc = json.loads(z.read("document.json"))
        items = [(i, z.read(i.filename)) for i in z.infolist() if i.filename != "document.json"]
    libs = (doc.get("libraries") or {}).get("enabled") or []
    changed = []
    for lib in libs:
        if not lib.get("path"):
            continue
        new = rel(lib["path"], path, root)
        if (lib["path"], lib.get("relative")) != (new, new):
            changed.append((lib["path"], new))
            lib["path"] = lib["relative"] = new
    if not changed:
        return []
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("document.json", json.dumps(doc, ensure_ascii=False))
        for info, data in items:
            z.writestr(info, data)
    os.replace(tmp, path)
    return changed


# ---------------------------------------------------------------- overrides kept across acceptUpdates

def descendants(doc, i, path=()):
    """(path of (name, index among same-name siblings) from the instance, node) of every child layer, nested instances
    included."""
    seen = {}
    for c in doc.n[i].get("children") or []:
        name = doc.n[c]["name"]
        seen[name] = seen.get(name, -1) + 1
        p = path + ((name, seen[name]),)
        yield p, doc.n[c]
        yield from descendants(doc, c, p)


def _pd(x):
    return {k: v for k, v in (x.get("plugin_data") or {}).items() if v}


def _library_copies(doc):
    return {v for c in (doc.d.get("libraries") or {}).get("components") or [] for v in c["ids"].values()}


def own_plugin_data(doc):
    """{id: pluginData} of layers outside the library copies whose pluginData differs from their source layer = the
    cluster file's overrides. acceptUpdates of a master whose structure changed resets every instance child to the
    master's pluginData, since FigCraft records no pluginData override."""
    lib = _library_copies(doc)
    out = {}
    for i, x in doc.n.items():
        if i in lib or x["type"] == "page":
            continue
        pd, s = _pd(x), x.get("source")
        if s is None and not pd:
            continue
        if s is None or pd != _pd(doc.n.get(s, {})):
            out[i] = pd
    return out


def inst_path(doc, i):
    """(outermost instance, path of (name, same-name index) from it to layer i): the key used when the id was rebuilt;
    None outside an instance."""
    chain, cur, top, depth = [], i, None, 0
    while True:
        p = doc.n[cur].get("parent")
        if p is None or doc.n[p]["type"] == "page":
            break
        name = doc.n[cur]["name"]
        sib = [c for c in doc.n[p].get("children") or [] if doc.n[c]["name"] == name]
        chain.append((name, sib.index(cur)))
        if doc.n[p]["type"] == "instance":
            top, depth = p, len(chain)
        cur = p
    return None if top is None else (top, tuple(reversed(chain[:depth])))


def _matcher(before, after):
    """Layer id in `before` -> id of the same layer in `after` (by id, then by layer path from the outermost instance);
    None when gone."""
    by_path = {}

    def find(i):
        if i in after.n:
            return i
        key = inst_path(before, i)
        if not key or key[0] not in after.n:
            return None
        if key[0] not in by_path:
            by_path[key[0]] = {p: n["id"] for p, n in descendants(after, key[0])}
        return by_path[key[0]].get(key[1])
    return find


def restore_plan(before, after, want):
    """-> (node.set steps putting the pluginData overrides back, [layers with an override missing in `after`])."""
    find = _matcher(before, after)
    fix, lost = [], []
    for i, pd in want.items():
        j = find(i)
        if j is None:
            lost.append(i)
            continue
        if _pd(after.n[j]) != pd:
            fix.append({"command": "node.set", "params": {"ids": [j], "pluginData": {**{k: "" for k in after.n[j].get("plugin_data") or {}}, **pd}}})
    return fix, lost


# text field -> its tag in FigCraft's `overrides`
TEXT_OVERRIDE = {"characters": "characters", "style": "textStyle", "runs": "textStyle"}


def _text_val(x, key):
    v = x.get(key)
    return (v or None) if key == "runs" else v


def own_text(doc):
    """{id: {field: value}} own text of text layers in instances (outside the library copies): fields tagged in
    `overrides` or different from the source layer. acceptUpdates of a master whose structure changed drops `runs`
    (a styled number inside a label) although the layer keeps its textStyle override, or stretches a run to the end."""
    lib = _library_copies(doc)
    out = {}
    for i, x in doc.n.items():
        s = x.get("source")
        if x["type"] != "text" or i in lib or s is None:
            continue
        src, flags = doc.n.get(s, {}), set(x.get("overrides") or [])
        own = {k: _text_val(x, k) for k, tag in TEXT_OVERRIDE.items() if tag in flags or _text_val(x, k) != _text_val(src, k)}
        if own:
            out[i] = own
    return out


def _range_style(st):
    """FigCraft style (snake_case) -> text.style params."""
    out = {"fontFamily": st["font_family"], "fontStyle": st["font_style"], "fontSize": st["font_size"],
           "textDecoration": st["decoration"], "textCase": st["case"]}
    lh, ls = st.get("line_height") or {"unit": "auto"}, st.get("letter_spacing") or {"unit": "percent", "value": 0}
    out["lineHeight"] = "auto" if lh["unit"] == "auto" else f"{lh['value']}%" if lh["unit"] == "percent" else lh["value"]
    out["letterSpacing"] = f"{ls['value']}%" if ls["unit"] == "percent" else ls["value"]
    if st.get("fills") is not None:
        out["textFills"] = st["fills"]
    if st.get("link") is not None:
        out["hyperlink"] = st["link"]
    return out


def _step_ids(steps):
    return {s["params"]["id"] if "id" in s["params"] else s["params"]["ids"][0] for s in steps}


def text_plan(before, after, want):
    """-> (steps putting own text back: characters, then the whole-layer style, then each run; [layers gone])."""
    find = _matcher(before, after)
    fix, lost = [], []
    for i, own in want.items():
        j = find(i)
        if j is None:
            lost.append(i)
            continue
        y = after.n[j]
        bad = [k for k, v in own.items() if _text_val(y, k) != v]
        if not bad:
            continue
        chars = own.get("characters", y.get("characters") or "")
        if "characters" in bad:
            fix.append({"command": "node.set", "params": {"ids": [j], "characters": chars}})
        st, runs = own.get("style", y["style"]), own.get("runs", _text_val(y, "runs")) or []
        if y["style"].get("style_id") and not st.get("style_id"):
            fix.append({"command": "style.detach", "params": {"ids": [j]}})
        fix.append({"command": "text.style", "params": {"id": j, "start": 0, "end": len(chars), **_range_style(st)}})
        if st.get("style_id"):
            fix.append({"command": "style.apply", "params": {"ids": [j], "style": st["style_id"]}})
        for r in runs:
            fix.append({"command": "text.style", "params": {"id": j, "start": r["start"], "end": r["end"], **_range_style(r["style"])}})
    return fix, lost


def update(f, drop_lost=False):
    """library.acceptUpdates keeping pluginData overrides and own text: snapshot, put back, check; anything still off ->
    the original file is restored."""
    fd, bak = tempfile.mkstemp(suffix=".figcraft")
    os.close(fd)
    shutil.copyfile(f, bak)
    try:
        before = Doc(read_doc(f))
        want, want_text = own_plugin_data(before), own_text(before)
        out = run([{"command": "library.acceptUpdates", "params": {}}], f)
        res = out[-1].get("result", {})
        if res.get("skipped"):
            die(1, f"{f}: library not readable: {res['skipped']}")
        log(f"{f}: took {res.get('components', 0)} component(s), {res.get('variables', 0)} variable(s), {res.get('styles', 0)} style(s)")
        after = Doc(read_doc(f))
        fix, _ = restore_plan(before, after, want)
        tfix, _ = text_plan(before, after, want_text)
        if fix or tfix:
            run(fix + tfix, f)
            log(f"{f}: put back {len(fix)} pluginData override(s), {len(_step_ids(tfix))} text layer(s) acceptUpdates reset")
        after = Doc(read_doc(f))
        fix, lost = restore_plan(before, after, want)
        tfix, tlost = text_plan(before, after, want_text)
        lines = [f"{before.n[i]['name']} [{i}] {json.dumps(want[i], ensure_ascii=False)}" for i in lost]
        lines += [f"{before.n[i]['name']} [{i}] text {json.dumps(want_text[i], ensure_ascii=False)[:160]}" for i in tlost]
        if fix or tfix or ((lost or tlost) and not drop_lost):
            bad = len(fix) + len(_step_ids(tfix))
            why = f"{bad} layer(s) still differ in pluginData / text" if bad else \
                f"{len(lines)} layer(s) with their own tags / text are gone after the update (removed from the kit?)"
            die(1, f"{f}: {why} -> original file restored, update not taken\n  " + "\n  ".join(lines[:40]) +
                ("\n  (accept the loss: --drop-lost)" if lines and not bad else ""))
        for line in lines:
            log(f"{f}: dropped the tags / text of a layer that is gone: {line}")
        kept = sum(1 for pd in want.values() if pd)
        log(f"{f}: kept {kept - len(lost)}/{kept} own pluginData, {len(want_text) - len(tlost)}/{len(want_text)} own text layers")
    except BaseException:
        shutil.copyfile(bak, f)
        raise
    finally:
        os.unlink(bak)


# ---------------------------------------------------------------- restore (after a master edit)

def plan_restore(before, cur, want):
    a, b = Doc(read_doc(before)), Doc(read_doc(cur))
    cmds = []
    for i, x in b.n.items():
        pb = x.get("plugin_data") or {}
        if str(i) in want:
            pa = want[str(i)]
        elif i in a.n:
            pa = a.n[i].get("plugin_data") or {}
        else:
            continue
        if pa != pb:
            cmds.append({"command": "node.set", "params": {"ids": [i], "pluginData": {**{k: "" for k in pb}, **pa}}})
    return cmds


def restore(before, f, want_path, write):
    want = {}
    if want_path:
        try:
            with open(want_path, encoding="utf-8") as fh:
                want = json.load(fh)
        except (OSError, ValueError) as exc:
            die(2, f"cannot read --want {want_path}: {exc}")
    cmds = plan_restore(before, f, want)
    log(f"{len(cmds)} node(s) to put back")
    if not write or not cmds:
        for c in cmds[:40]:
            print("   ", json.dumps(c["params"], ensure_ascii=False))
        if len(cmds) > 40:
            print(f"    ... {len(cmds) - 40} more")
        return
    run(cmds, f)
    log(f"wrote {f} (an app tab holding it: file.revert to reload)")


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["add", "publish", "update", "relink", "restore"])
    ap.add_argument("files", nargs="*", help="restore: <before.figcraft> <file.figcraft>; else the cluster files")
    ap.add_argument("--kit", help="the kit .figcraft whose masters are published (add, publish)")
    ap.add_argument("--root", help="repo root a library path is mapped into (default: git top level, else the current folder)")
    ap.add_argument("--drop-lost", action="store_true", help="update: accept losing the tags of layers the new kit removed")
    ap.add_argument("--want", help="restore: json {id: pluginData} for nodes changed on purpose or new")
    ap.add_argument("--write", action="store_true", help="restore: write the file (default: print the steps)")
    a = ap.parse_args()

    root = a.root
    if not root:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        root = r.stdout.strip() if r.returncode == 0 else os.getcwd()
    root = os.path.abspath(root)

    if a.mode in ("add", "publish"):
        if not a.kit:
            die(2, f"{a.mode} needs --kit <kit.figcraft>")
        if not os.path.exists(a.kit):
            die(2, f"no kit file {a.kit}")
    if a.mode == "publish":
        out = run([{"command": "library.publish", "params": {}}], a.kit)
        log(f"publish {a.kit}: {out[-1].get('result')}")
        return 0
    if a.mode == "restore":
        if len(a.files) != 2:
            die(2, "restore needs <before.figcraft> <file.figcraft>")
        for p in a.files:
            if not os.path.exists(p):
                die(2, f"no file {p}")
        restore(a.files[0], a.files[1], a.want, a.write)
        return 0
    if not a.files:
        die(2, f"{a.mode} needs at least one .figcraft file")
    for f in a.files:
        if not os.path.exists(f):
            die(2, f"no file {f}")
        f = os.path.abspath(f)
        if a.mode == "add":
            run([{"command": "library.add", "params": {"path": os.path.abspath(a.kit)}}], f)
        elif a.mode == "update":
            update(f, a.drop_lost)
        for old, new in relink(f, root):
            log(f"{f}: {old} -> {new}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
