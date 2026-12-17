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

One Unity pass imports every --file (FigCraftBridge.Editor.Batch.FigCraftPipeline): the Editor open on the project
runs it (request file in Library/FigCraftBridge/requests, no second Unity), else one batch Unity (--batch forces
that). Each file writes a JSON report (Library/FigCraftBridge/batch-report[-n].json); hashes are kept per file. This
script prints a timing table and the per-screen result.

Exit 0 = imported and every screen passed its visual check; 1 = import error, a check below its score or a time-out;
2 = could not run (no figcraft-cli, no Unity, an unknown screen name, an open Editor that does not pick the run).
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
        return resolve_mirrors(json.load(fh))


def resolve_mirrors(doc, plugin_data=True):
    """figcraft-cli 0.21 saves the layers inside an instance as mirrors: `mirror: true`, the master layer in `source` and
    only the layer's own values (overrides, size, transform), no `type` or `name`. Fill each mirror in from its source
    chain, as FigCraft reads it: own values win, plugin data merges key by key, a mirror that is an instance
    (`kind.type`) takes that type and its `component`, a mirror with its own characters keeps no runs of the master.
    plugin_data=False keeps each layer's own plugin data only (kitlib: what a library update drops and must put back).
    In place on `doc["nodes"]`; returns `doc`. Same rule as FigCraftMirrors.Resolve on the C# side."""
    nodes = doc.get("nodes") or {}
    done = {}

    def full(key, depth):
        if key in done:
            return done[key]
        n = nodes.get(key)
        if not isinstance(n, dict) or n.get("mirror") is not True or depth > 64:
            return n
        m = {}
        src = full(str(n.get("source")), depth + 1) if isinstance(n.get("source"), int) else None
        if isinstance(src, dict):
            m = {k: v for k, v in src.items()
                 if k not in ("id", "parent", "children") and not (k == "runs" and "characters" in n)}
        inherited = m.pop("plugin_data", None)
        if not plugin_data:
            inherited = None
        elif inherited is not None:
            m["plugin_data"] = inherited
        m.update(n)
        if isinstance(inherited, dict) and isinstance(n.get("plugin_data"), dict):
            m["plugin_data"] = {**inherited, **n["plugin_data"]}
        kind = n.get("kind")
        if isinstance(kind, dict) and kind.get("type"):
            m["type"] = kind["type"]
            for k in ("component", "props"):
                if k in kind:
                    m[k] = kind[k]
        done[key] = m
        return m

    for key in [k for k, v in nodes.items() if isinstance(v, dict) and v.get("mirror") is True]:
        full(key, 0)
    nodes.update(done)
    return doc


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


# ---------------------------------------------------------------- one Unity pass (open Editor or batch)

PIPELINE = "FigCraftBridge.Editor.Batch.FigCraftPipeline.Batch"
REQUEST_DIR = "Library/FigCraftBridge/requests"
# An open Editor picks a request when idle (not compiling, not in Play): it may first finish a domain reload
EDITOR_PICK_TIMEOUT = 120


def run_request(request, timeout, unity=None, build_target=None, log_name="run", on_line=None, use_editor=True):
    """Run a FigCraftPipeline request (imports, skin job, after-step) in ONE Unity pass.

    The Editor open on this project picks it from Library/FigCraftBridge/requests (bridge >= 0.1.20); else one Unity
    batch runs it. Returns (result dict, seconds, "editor" | "batch")."""
    os.makedirs(REQUEST_DIR, exist_ok=True)
    rid = time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}"
    req_path = os.path.join(REQUEST_DIR, rid + ".request.json")
    res_path = os.path.join(REQUEST_DIR, rid + ".result.json")
    request = dict(request, result=res_path)
    if use_editor and editor_open():
        tmp = req_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(request, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, req_path)
        log(f"the open Editor runs it (request {req_path})")
        t0 = time.time()
        while not os.path.exists(res_path):
            waited = time.time() - t0
            if os.path.exists(req_path) and waited > EDITOR_PICK_TIMEOUT:
                remove([req_path])
                die(2, f"the open Editor did not pick the request in {EDITOR_PICK_TIMEOUT} s: is the bridge >= 0.1.20 "
                       "compiled there, and the Editor idle (not compiling, not in Play mode, no modal dialog)?")
            if waited > timeout:
                die(1, f"the open Editor did not finish in {timeout} s (request {req_path})")
            time.sleep(0.3)
        result = read_json(res_path)
        remove([res_path])
        return result, time.time() - t0, "editor"

    if editor_open():
        die(2, "an Editor holds this project (Temp/UnityLockfile)")
    with open(req_path, "w", encoding="utf-8") as fh:
        json.dump(request, fh, ensure_ascii=False, indent=1)
    os.makedirs(LOG_DIR, exist_ok=True)
    log_path = os.path.join(LOG_DIR, time.strftime(f"{log_name}-%Y%m%d-%H%M%S.log"))
    env = dict(os.environ, FCB_REQUEST=os.path.abspath(req_path))
    cmd = [unity_binary(unity), "-batchmode", "-projectPath", os.getcwd(), "-executeMethod", PIPELINE]
    if build_target:
        cmd += ["-buildTarget", build_target]
    log(f"Unity batch (limit {timeout} s), log {log_path}")
    code, seconds = launch(cmd, env, log_path, timeout, on_line or (lambda line, t: None))
    result = read_json(res_path)
    remove([req_path, res_path])
    if not result:
        result = {"exitCode": code or 1, "error": "Unity wrote no result (compile error, or a bridge older than 0.1.20?)"}
    return result, seconds, "batch"


# ---------------------------------------------------------------- state (per file)

def read_state():
    state = read_json(STATE)
    if "files" in state:
        return state
    # before multi-file runs: {"file": ..., "screens": {...}}
    return {"files": {state["file"]: state.get("screens", {})}} if state.get("file") else {"files": {}}


def save_state(state, file, screens):
    state.setdefault("files", {})[file] = screens
    write_state(state)


# ---------------------------------------------------------------- main

def main():
    # Unity log lines hold arrows and accents: a Windows console (cp1252) would crash on print
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("screens", nargs="?", help="frame names, comma separated (empty = the changed screens)")
    ap.add_argument("--all", action="store_true", help="every frame of the screens page")
    ap.add_argument("--list", action="store_true", help="print which screens changed and stop")
    ap.add_argument("--project", default=".", help="Unity project root (default: current folder)")
    ap.add_argument("--settings", default=DEFAULT_SETTINGS, help="bridge settings asset")
    ap.add_argument("--file", action="append", default=[],
                    help="a .figcraft for this run (repeatable: every file in one Unity pass; default: the settings asset's)")
    ap.add_argument("--no-check", action="store_true", help="skip the visual check")
    ap.add_argument("--offline", action="store_true", help="rebuild from the cached document, do not read the file")
    ap.add_argument("--seed", action="store_true", help="record the current hashes as imported, do not open Unity")
    ap.add_argument("--batch", action="store_true", help="never use the open Editor (it must be closed)")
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
    page = fields.get("ScreensPageName") or "Screens"
    files = args.file or [fields.get("FigCraftFile") or ""]
    if not files[0]:
        die(2, "the settings asset names no FigCraft file (pass --file)")

    t_all = time.time()
    salt = salt_hash(args.salt)
    state = read_state()
    folder = screen_prefab_folder(fields)
    wanted = [s.strip() for s in (args.screens or "").split(",") if s.strip()]
    plan = []  # (file, hashes, targets)
    found = set()
    for i, file in enumerate(files):
        doc = load_doc(file, DOC_JSON if i == 0 else DOC_JSON[:-5] + f"-{i}.json")
        hashes = screen_hashes(doc, page, salt)
        old = state["files"].get(file, {})
        if args.all:
            targets = sorted(hashes)
        elif wanted:
            targets = [s for s in wanted if s in hashes]
            found.update(targets)
        else:
            targets = sorted(n for n, h in hashes.items()
                             if old.get(n) != h or not os.path.exists(os.path.join(folder, n + ".prefab")))
        plan.append((file, hashes, targets))
        log(f"{file}: {len(hashes)} screens; to import {len(targets)}: {', '.join(targets) or '-'}")
    unknown = [s for s in wanted if s not in found]
    if wanted and unknown:
        die(2, f"no frame on page {page} of {', '.join(files)}: {', '.join(unknown)}")
    t_hash = time.time() - t_all
    all_targets = [t for _, _, ts in plan for t in ts]

    result = {"files": files, "targets": all_targets, "exitCode": 0}
    if args.seed:
        for file, hashes, _ in plan:
            save_state(state, file, hashes)
        log(f"recorded the hashes of {len(plan)} file(s) in {STATE}")
    if args.seed or args.list or not all_targets:
        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump(result, fh, indent=1)
        return 0

    timeout = args.timeout or max(SILENT_TIMEOUT, BASE_TIMEOUT + PER_SCREEN * len(all_targets))
    imports, reports_at = [], []
    for i, (file, _, targets) in enumerate(plan):
        if not targets:
            continue
        report_path = REPORT if not imports else REPORT[:-5] + f"-{len(imports)}.json"
        if os.path.exists(report_path):
            os.remove(report_path)
        imports.append({"file": file if args.file else "", "screens": targets, "root": "", "offline": args.offline,
                        "check": not args.no_check, "reportPath": report_path})
        reports_at.append((file, report_path))

    remove(args.clean + ["Temp/__Backupscenes"])
    restore_paths = args.restore + [args.settings]
    clean_before = dirty(restore_paths)
    marks = {}

    def on_line(line, t):
        for key, rx in MARKS:
            if key not in marks and rx.search(line):
                marks[key] = t
        if line.startswith("[FigCraftBatch]") or line.startswith("[FigmaVisualCheck]") \
                or line.startswith("[FigCraftPipeline]") or "error CS" in line or "Scripts have compiler errors" in line:
            print("  " + line.rstrip(), flush=True)

    run, t_unity, where = run_request({"imports": imports}, timeout, args.unity, args.build_target, "import", on_line,
                                      use_editor=not args.batch)
    restored = restore(restore_paths, clean_before) if where == "batch" else []
    remove(args.clean)
    code = run.get("exitCode", 1)

    failed, rows = [], [("read + hash (figcraft-cli convert, outside Unity)", t_hash)]
    if "unity_ready" in marks:
        rows.append(("Unity start", marks["unity_ready"]))
    reports = []
    for file, report_path in reports_at:
        report = read_json(report_path)
        reports.append(report)
        passed = {s["name"] for s in report.get("screens", []) if s.get("passed")}
        targets = next(ts for f, _, ts in plan if f == file)
        hashes = next(h for f, h, _ in plan if f == file)
        done = [n for n in targets if n in passed]
        if done:
            screens = dict(state["files"].get(file, {}))
            screens.update({n: hashes[n] for n in done})
            save_state(state, file, screens)
        failed += [n for n in targets if n not in done]
        tag = f" ({os.path.basename(file)})" if len(reports_at) > 1 else ""
        for key, label in (("readSeconds", "read the file in Unity"), ("importSeconds", "import"),
                           ("checkSeconds", "visual check")):
            if report.get(key):
                rows.append((label + tag, report[key]))
    if not any(reports) and code == 0:
        code = 1
        log("Unity wrote no import report (the batch method did not run: compile error?)")
    if "exit" in marks and where == "batch":
        rows.append(("Unity exit", t_unity - marks["exit"]))
    rows += [(f"Unity total ({'open Editor' if where == 'editor' else 'batch'})", t_unity), ("TOTAL", time.time() - t_all)]
    print()
    for name, sec in rows:
        print(f"  {sec:7.1f} s  {name}")
    for report in reports:
        for s in report.get("screens", []):
            state_word = "PASS" if s.get("passed") else "FAIL"
            extra = f" min {s['minScore']:.3f}" if s.get("checkedVisual") else ""
            print(f"  {state_word} {s['name']}{extra}" + (f"  {s['error']}" if s.get("error") else ""))
            for f in s.get("failing", [])[:5]:
                print(f"      {f}")
        if report.get("error"):
            log(f"error: {report['error']}")
    if run.get("error"):
        log(f"error: {run['error']}")
    if failed:
        log(f"not passed ({len(failed)}), the next run retries: {', '.join(failed)}")
    if restored:
        log(f"put back from git ({len(restored)}): {', '.join(restored)}")
    result.update({"exitCode": code, "failed": failed, "report": reports[0] if len(reports) == 1 else reports,
                   "where": where, "seconds": dict(rows)})
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1)
    log(f"exit {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
