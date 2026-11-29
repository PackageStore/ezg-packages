#!/usr/bin/env python3
"""FigCraft -> Unity in one headless command: import only the screens that changed since the last import that passed.

  python3 <bridge>/Tools~/figcraft_import.py                  # changed screens; nothing changed -> Unity is not opened
  python3 <bridge>/Tools~/figcraft_import.py Screen-A,Screen-B
  python3 <bridge>/Tools~/figcraft_import.py --all
  python3 <bridge>/Tools~/figcraft_import.py --list           # print which screens changed, import nothing

Run it from the Unity project root (or pass --project). <bridge> is the package folder: the path of a `file:`
reference, or Library/PackageCache/com.ezg.figcraft-bridge@<hash>. The file, screens page and output root come from
the bridge settings asset (Assets/FigCraftBridgeSettings.asset); --file overrides the file for this run.

A screen has changed when the hash of its layer subtree (without the frame's own canvas position), every component it
uses (transitively, with its component set's own fields), the styles and variables it names and its image hashes
differs from the last passing import, or its prefab is missing. The document is read with `figcraft-cli convert`
outside Unity (~0.2 s). The hash is salted with the bridge version and any --salt file, so a bridge update re-imports
every screen. A screen whose check fails keeps its old hash, so the next run retries it.

Unity runs FigCraftBridge.Editor.Batch.FigCraftBatch.Import in batchmode and writes a JSON report
(Library/FigCraftBridge/batch-report.json). This script prints a timing table and the per-screen result.

Exit 0 = imported and every screen passed its visual check; 1 = import error, a check below its score or a time-out;
2 = could not run (an Editor holds the project, no figcraft-cli, no Unity, an unknown screen name).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

METHOD = "FigCraftBridge.Editor.Batch.FigCraftBatch.Import"
PACKAGE = "com.ezg.figcraft-bridge"
STATE = "Library/FigCraftBridge/import-state.json"
DOC_JSON = "Library/FigCraftBridge/convert.json"
REPORT = "Library/FigCraftBridge/batch-report.json"
LOG_DIR = "Library/FigCraftBridge/logs"
DEFAULT_SETTINGS = "Assets/FigCraftBridgeSettings.asset"
CLI_TIMEOUT = 60
# Measured 2026-11-28 on a warm project: one screen ~26 s, 39 screens ~80 s. Default limit 90 s + 9 s per screen
# (>= 1.5x measured), at least 180 s. A Unity log silent for 180 s is a hang.
SILENT_TIMEOUT = 180
BASE_TIMEOUT = 90
PER_SCREEN = 9
HERE = os.path.dirname(os.path.abspath(__file__))


def log(msg):
    print(f"[figcraft_import] {msg}", flush=True)


def die(code, msg):
    log(msg)
    sys.exit(code)


# ---------------------------------------------------------------- settings

def read_settings(path):
    """The few fields of the settings asset this script needs, read from its YAML lines."""
    fields = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                m = re.match(r"^  (\w+): ?(.*)$", line.rstrip("\n"))
                if m and m.group(1) not in fields:
                    fields[m.group(1)] = m.group(2).strip()
    except OSError:
        die(2, f"no settings asset at {path} (create one from Project Settings > FigCraft Bridge, or pass --settings)")
    return fields


def screen_prefab_folder(fields):
    folder = fields.get("ScreenPrefabFolder") or ""
    if folder:
        return folder
    root = fields.get("AssetsRootFolder") or "Assets/_Project/UI"
    return root.rstrip("/") + "/Screens"


# ---------------------------------------------------------------- per-screen hash

def find_cli():
    for path in (shutil.which("figcraft-cli"), os.path.expanduser("~/.local/bin/figcraft-cli"),
                 "/opt/homebrew/bin/figcraft-cli", "/usr/local/bin/figcraft-cli"):
        if path and os.path.exists(path):
            return path
    die(2, "figcraft-cli not found (~/.local/bin, /opt/homebrew/bin, /usr/local/bin, PATH)")


def load_doc(path, out):
    if not os.path.exists(path):
        die(2, f"no FigCraft file at {path}")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    r = subprocess.run([find_cli(), "convert", path, out], capture_output=True, text=True, timeout=CLI_TIMEOUT)
    if r.returncode != 0:
        die(2, f"figcraft-cli convert failed: {r.stderr.strip()[-400:]}")
    with open(out, encoding="utf-8") as fh:
        return json.load(fh)


def screen_nodes(doc, page_name):
    nodes = doc["nodes"]
    out = []

    def walk(nid, parent_type):
        n = nodes[str(nid)]
        if n["type"] == "frame" and parent_type in ("page", "section"):
            out.append(n)
        for c in n.get("children") or []:
            walk(c, n["type"])

    for pid in doc["pages"]:
        page = nodes[str(pid)]
        if page["name"].strip().lower() == page_name.strip().lower():
            for c in page.get("children") or []:
                walk(c, "page")
    return out


def screen_hashes(doc, page_name, salt):
    nodes = doc["nodes"]
    styles = {s["id"]: s for s in doc.get("styles") or []}
    variables = {v["id"]: v for v in (doc.get("variables") or {}).get("variables") or []}
    id_re = re.compile(r"^(S:\d+|VariableID:\d+)$")

    def refs(value, found):
        if isinstance(value, str):
            if id_re.match(value):
                found.add(value)
        elif isinstance(value, dict):
            for v in value.values():
                refs(v, found)
        elif isinstance(value, list):
            for v in value:
                refs(v, found)

    def subtree(nid, acc, comps):
        n = nodes[str(nid)]
        acc[str(nid)] = n
        for key in ("component", "source"):
            if isinstance(n.get(key), int):
                comps.add(n[key])
        for c in n.get("children") or []:
            subtree(c, acc, comps)

    result = {}
    for screen in screen_nodes(doc, page_name):
        acc, comps, done = {}, set(), set()
        subtree(screen["id"], acc, comps)
        while comps - done:
            cid = (comps - done).pop()
            done.add(cid)
            if str(cid) not in nodes:
                continue
            subtree(cid, acc, comps)
            parent = nodes[str(cid)].get("parent")
            if parent is not None and nodes.get(str(parent), {}).get("type") == "componentSet":
                acc[str(parent)] = {k: v for k, v in nodes[str(parent)].items() if k != "children"}
        root = dict(acc[str(screen["id"])])
        root.pop("transform", None)
        root.pop("parent", None)
        acc[str(screen["id"])] = root
        found = set()
        refs(acc, found)
        blob = {"salt": salt, "nodes": acc, "refs": {k: styles.get(k) or variables.get(k) for k in sorted(found)}}
        result[screen["name"]] = hashlib.sha256(
            json.dumps(blob, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return result


def salt_hash(extra):
    h = hashlib.sha256()
    try:
        with open(os.path.join(HERE, "..", "package.json"), encoding="utf-8") as fh:
            h.update(b"bridge\0" + json.load(fh).get("version", "").encode())
    except (OSError, ValueError):
        pass
    try:
        with open("Packages/manifest.json", encoding="utf-8") as fh:
            h.update(b"manifest\0" + "\n".join(l for l in fh if PACKAGE in l).encode())
    except OSError:
        pass
    for path in extra:
        with open(path, "rb") as fh:
            h.update(path.encode() + b"\0" + fh.read())
    return h.hexdigest()


def read_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def write_state(state):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1, sort_keys=True)


# ---------------------------------------------------------------- Unity

def unity_binary(override):
    if override:
        return override
    if os.environ.get("UNITY_PATH"):
        return os.environ["UNITY_PATH"]
    with open("ProjectSettings/ProjectVersion.txt", encoding="utf-8") as fh:
        version = re.search(r"m_EditorVersion:\s*(\S+)", fh.read()).group(1)
    candidates = [f"/Applications/Unity/Hub/Editor/{version}/Unity.app/Contents/MacOS/Unity",
                  f"C:/Program Files/Unity/Hub/Editor/{version}/Editor/Unity.exe",
                  os.path.expanduser(f"~/Unity/Hub/Editor/{version}/Editor/Unity")]
    for path in candidates:
        if os.path.exists(path):
            return path
    die(2, f"Unity {version} not found (pass --unity or set UNITY_PATH)")


def editor_open():
    lock = os.path.join("Temp", "UnityLockfile")
    if not os.path.exists(lock):
        return False
    if os.name == "nt":
        try:
            os.rename(lock, lock)
            return False
        except OSError:
            return True
    r = subprocess.run(["lsof", "-t", lock], capture_output=True, text=True)
    return bool(r.stdout.strip())


def dirty(paths):
    if not paths:
        return set()
    r = subprocess.run(["git", "status", "--porcelain", "--"] + paths, capture_output=True, text=True)
    return {line[3:].strip('"') for line in r.stdout.splitlines() if line}


def restore(paths, clean_before):
    back = sorted(p for p in dirty(paths) if p not in clean_before)
    tracked = [p for p in back if subprocess.run(["git", "ls-files", "--error-unmatch", p],
                                                 capture_output=True).returncode == 0]
    if tracked:
        subprocess.run(["git", "checkout", "--"] + tracked, check=False)
    return tracked


def remove(paths):
    for p in paths:
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        elif os.path.exists(p):
            os.remove(p)


MARKS = [("unity_ready", re.compile(r"\[Project\] Loading completed")),
         ("read", re.compile(r"\[FigCraftBatch\] read ")),
         ("import", re.compile(r"\[FigCraftBatch\] import ")),
         ("exit", re.compile(r"\[FigCraftBatch\] exit "))]


def launch(cmd, env, log_path, timeout, on_line):
    """Run Unity, copy its log with second marks to log_path, call on_line(line, t) per line.
    Returns (exit code, seconds); past the time limit or SILENT_TIMEOUT s without new log -> stopped, code 1."""
    raw_path = log_path[:-4] + ".unity.log"
    cmd = cmd + ["-logFile", raw_path]
    t0 = time.time()
    # Unity writes its log to a file, not a pipe: its child daemons keep stdout open after Unity exits, so reading a
    # pipe to EOF hangs. Poll the process and read the new part of the file.
    p = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    last_output = t0
    with open(log_path, "w", encoding="utf-8") as out:
        pending, pos = "", 0
        while True:
            exited = p.poll() is not None
            lines = []
            if os.path.exists(raw_path):
                with open(raw_path, encoding="utf-8", errors="replace") as fh:
                    fh.seek(pos)
                    chunk = fh.read()
                    pos = fh.tell()
                if chunk:
                    last_output = time.time()
                    pending += chunk
                    *lines, pending = pending.split("\n")
                    lines = [l + "\n" for l in lines]
            if exited and pending:
                lines.append(pending + "\n")
                pending = ""
            now = time.time()
            if not exited and (now - t0 > timeout or now - last_output > SILENT_TIMEOUT):
                why = "time limit" if now - t0 > timeout else f"no new log for {SILENT_TIMEOUT} s"
                log(f"Unity {why}: stopping pid {p.pid}")
                p.terminate()
                try:
                    p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    p.kill()
                return 1, time.time() - t0
            for line in lines:
                t = time.time() - t0
                out.write(f"{t:8.2f} {line}")
                on_line(line, t)
            if exited:
                break
            time.sleep(0.5)
    if os.path.exists(raw_path):
        os.remove(raw_path)
    return p.returncode, time.time() - t0


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("screens", nargs="?", help="frame names, comma separated (empty = the changed screens)")
    ap.add_argument("--all", action="store_true", help="every frame of the screens page")
    ap.add_argument("--list", action="store_true", help="print which screens changed and stop")
    ap.add_argument("--project", default=".", help="Unity project root (default: current folder)")
    ap.add_argument("--settings", default=DEFAULT_SETTINGS, help="bridge settings asset")
    ap.add_argument("--file", help="the .figcraft for this run (default: the settings asset's)")
    ap.add_argument("--no-check", action="store_true", help="skip the visual check")
    ap.add_argument("--offline", action="store_true", help="rebuild from the cached document, do not read the file")
    ap.add_argument("--seed", action="store_true", help="record the current hashes as imported, do not open Unity")
    ap.add_argument("--timeout", type=int, help="seconds for Unity (default 90 + 9 per screen, at least 180)")
    ap.add_argument("--unity", help="Unity binary (default: UNITY_PATH, else the Hub path of ProjectVersion.txt)")
    ap.add_argument("--build-target", help="-buildTarget for Unity (keep the project's target to avoid a switch)")
    ap.add_argument("--salt", action="append", default=[], help="file whose change re-imports every screen")
    ap.add_argument("--restore", action="append", default=[],
                    help="path Unity rewrites on open: put back from git after the run, when it was clean before")
    ap.add_argument("--clean", action="append", default=[], help="path deleted before and after the run")
    ap.add_argument("--json", help="also write the result (targets, report, timings) to this file")
    args = ap.parse_args()
    os.chdir(args.project)
    if not os.path.isdir("Assets") or not os.path.isdir("ProjectSettings"):
        die(2, "not a Unity project root (pass --project)")

    fields = read_settings(args.settings)
    file = args.file or fields.get("FigCraftFile") or ""
    page = fields.get("ScreensPageName") or "Screens"
    if not file:
        die(2, "the settings asset names no FigCraft file (pass --file)")

    t_all = time.time()
    doc = load_doc(file, DOC_JSON)
    hashes = screen_hashes(doc, page, salt_hash(args.salt))
    t_hash = time.time() - t_all
    state = read_json(STATE)
    old = state.get("screens", {}) if state.get("file") == file else {}
    folder = screen_prefab_folder(fields)

    if args.all:
        targets = sorted(hashes)
    elif args.screens:
        targets = [s.strip() for s in args.screens.split(",") if s.strip()]
        unknown = [s for s in targets if s not in hashes]
        if unknown:
            die(2, f"no frame on page {page}: {', '.join(unknown)}")
    else:
        targets = sorted(n for n, h in hashes.items()
                         if old.get(n) != h or not os.path.exists(os.path.join(folder, n + ".prefab")))
    log(f"read + hash {len(hashes)} screens {t_hash:.1f} s; to import {len(targets)}: {', '.join(targets) or '-'}")

    result = {"file": file, "targets": targets, "exitCode": 0}
    if args.seed:
        write_state({"file": file, "screens": hashes})
        log(f"recorded {len(hashes)} hashes in {STATE}")
    if args.seed or args.list or not targets:
        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(result, fh, indent=1)
        return 0
    if editor_open():
        die(2, "an Editor holds this project (Temp/UnityLockfile): close it, or call FigCraftBatch.RunAsync inside it")

    timeout = args.timeout or max(SILENT_TIMEOUT, BASE_TIMEOUT + PER_SCREEN * len(targets))
    remove(args.clean + ["Temp/__Backupscenes"])
    restore_paths = args.restore + [args.settings]
    clean_before = dirty(restore_paths)
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, time.strftime("import-%Y%m%d-%H%M%S.log"))
    if os.path.exists(REPORT):
        os.remove(REPORT)
    env = dict(os.environ, FCB_SCREENS=",".join(targets), FCB_REPORT=REPORT)
    if args.file:
        env["FCB_FILE"] = args.file
    if args.no_check:
        env["FCB_CHECK"] = "0"
    if args.offline:
        env["FCB_OFFLINE"] = "1"
    cmd = [unity_binary(args.unity), "-batchmode", "-projectPath", os.getcwd(), "-executeMethod", METHOD]
    if args.build_target:
        cmd += ["-buildTarget", args.build_target]
    marks = {}

    def on_line(line, t):
        for key, rx in MARKS:
            if key not in marks and rx.search(line):
                marks[key] = t
        if line.startswith("[FigCraftBatch]") or line.startswith("[FigmaVisualCheck]") \
                or "error CS" in line or "Scripts have compiler errors" in line:
            print("  " + line.rstrip(), flush=True)

    log(f"Unity batch (limit {timeout} s), log {log_path}")
    code, t_unity = launch(cmd, env, log_path, timeout, on_line)
    restored = restore(restore_paths, clean_before)
    remove(args.clean)

    report = read_json(REPORT)
    passed = {s["name"] for s in report.get("screens", []) if s.get("passed")}
    if code == 0 and not report:
        code = 1
        log("Unity exited 0 but wrote no report (the batch method did not run: compile error?)")
    done = [n for n in targets if n in passed]
    if done:
        screens = dict(old)
        screens.update({n: hashes[n] for n in done})
        write_state({"file": file, "screens": screens})
    failed = [n for n in targets if n not in done]

    print()
    rows = [("read + hash (figcraft-cli convert, outside Unity)", t_hash)]
    if "unity_ready" in marks:
        rows.append(("Unity start", marks["unity_ready"]))
    for key, label in (("readSeconds", "read the file in Unity"), ("importSeconds", "import"),
                       ("checkSeconds", "visual check")):
        if report.get(key):
            rows.append((label, report[key]))
    if "exit" in marks:
        rows.append(("Unity exit", t_unity - marks["exit"]))
    rows += [("Unity total", t_unity), ("TOTAL", time.time() - t_all)]
    for name, sec in rows:
        print(f"  {sec:7.1f} s  {name}")
    for s in report.get("screens", []):
        state_word = "PASS" if s.get("passed") else "FAIL"
        extra = f" min {s['minScore']:.3f}" if s.get("checkedVisual") else ""
        print(f"  {state_word} {s['name']}{extra}" + (f"  {s['error']}" if s.get("error") else ""))
        for f in s.get("failing", [])[:5]:
            print(f"      {f}")
    if report.get("error"):
        log(f"error: {report['error']}")
    if failed:
        log(f"not passed ({len(failed)}), the next run retries: {', '.join(failed)}")
    if restored:
        log(f"put back from git ({len(restored)}): {', '.join(restored)}")
    result.update({"exitCode": code, "failed": failed, "report": report, "seconds": dict(rows)})
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1)
    log(f"exit {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
